"""Build the data behind index.html from results/*.jsonl.

    python scripts/build_site_data.py

Writes assets/site/data.js. Nothing on the page is typed by hand: every number,
every predicted value and every pass/fail mark comes from the committed run
files, and the "What this data is not" block is copied out of README.md so it
cannot drift from the README.

The page itself is static: this script is how its data is regenerated, not a
build step you need to serve it.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
OUT = ROOT / "assets" / "site" / "data.js"

sys.path.insert(0, str(ROOT))
from bench.score import _item_key_exact, _match_items  # noqa: E402  (the scorer's own matcher)

RUNS = [
    ("oracle", "gold"),
    ("paddle", "prep"),
    ("tesseract", "native"),
    ("tesseract", "prep"),
]

FIELDS = ("merchant", "date", "total", "vat", "items")

SHOWCASE = [
    ("two-line-items", "bakery_sweets-0000188"),
    ("page-mode-receipt", "cafe-0000171"),
    ("unlabelled-total", "bakery_sweets-0000183"),
]


def run_key(engine, cond):
    return f"{engine}/{cond}"


def num(x, nd=2):
    if x is None:
        return None
    v = round(float(x), nd)
    return int(v) if v == int(v) else v


def items_rows(items):
    out = []
    for it in items or []:
        out.append([it.get("name"), num(it.get("qty")), num(it.get("unit_price"), 4),
                    num(it.get("amount"))])
    return out


def pred_pack(pred):
    pred = pred or {}
    out = {"m": None, "d": None, "dr": None, "t": None, "tr": None, "v": None, "it": []}
    if pred.get("merchant"):
        out["m"] = pred["merchant"].get("raw")
    if pred.get("date"):
        out["d"] = pred["date"].get("iso")
        out["dr"] = pred["date"].get("raw")
    if pred.get("total"):
        out["t"] = num(pred["total"].get("value"))
        out["tr"] = pred["total"].get("raw")
    if pred.get("vat"):
        out["v"] = num(pred["vat"].get("value"))
        out["vr"] = pred["vat"].get("raw")
    out["it"] = items_rows(pred.get("items"))
    return out


def gold_pack(g):
    return {
        "m": (g.get("merchant") or {}).get("raw"),
        "d": (g.get("date") or {}).get("iso"),
        "t": num((g.get("total") or {}).get("value")),
        "v": num((g.get("vat") or {}).get("value")),
        "n": len(g.get("items") or []),
        "it": items_rows(g.get("items")),
        "meta": g.get("meta") or {},
    }


def score_pack(s):
    out = {}
    for f in ("merchant", "date", "total", "vat"):
        cell = s[f]
        out[f] = [int(bool(cell.get("exact"))), int(bool(cell.get("norm"))),
                  1 if cell.get("gold_absent") else 0]
    it = s["items"]
    out["items"] = {
        "tp": it["exact"]["tp"],
        "pr": it["pred_rows"],
        "gr": it["gold_rows"],
        "f1": round(it["exact"]["f1"], 4),
        "np": it["norm"]["tp"],
        "nf1": round(it["norm"]["f1"], 4),
    }
    return out


def readme_section(name):
    text = (ROOT / "README.md").read_text()
    m = re.search(rf"^## {re.escape(name)}\s*$(.*?)(?=^## |\Z)", text, re.S | re.M)
    if not m:
        raise SystemExit(f"README section not found: {name}")
    return m.group(1).strip()


def md_inline(s):
    """Escape, then put back **bold** and `code` only. No other rewriting."""
    s = (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`(.+?)`", r"<code>\1</code>", s)
    s = s.replace("&mdash;", "\u2014")
    return s


def failures_md():
    """The three written-up failures, heading and prose, straight from examples/failures.md."""
    text = (ROOT / "examples" / "failures.md").read_text()
    out = []
    for chunk in re.split(r"^## ", text, flags=re.M)[1:]:
        lines = chunk.splitlines()
        title = lines[0].strip()
        rest = lines[1:]
        slug = None
        paras, cur = [], []
        for line in rest:
            st = line.strip()
            if not st:
                if cur:
                    paras.append(" ".join(cur))
                    cur = []
                continue
            if st.startswith("|") or st.startswith("!["):
                continue
            m = re.match(r"^`([a-z0-9-]+)`", st)
            if m and slug is None and len(cur) == 0 and not paras:
                slug = m.group(1)
                continue
            cur.append(st)
        if cur:
            paras.append(" ".join(cur))
        out.append({"slug": slug, "title": title, "paras": paras})
    return out


def limits_html():
    """The README's own limits section, verbatim, as list items."""
    body = readme_section("What this data is not")
    items = []
    for line in body.splitlines():
        line = line.strip()
        if line.startswith("* "):
            items.append(md_inline(line[2:].strip()))
    return items


def main():
    runs = {}
    for engine, cond in RUNS:
        p = RESULTS / f"hf120__{engine}__{cond}.jsonl"
        rows = [json.loads(line) for line in p.read_text().splitlines() if line.strip()]
        meta = json.loads(p.with_suffix(".meta.json").read_text())
        runs[(engine, cond)] = (rows, meta)

    base = runs[("oracle", "gold")][0]
    order = [r["id"] for r in base]

    receipts = []
    for rid in order:
        rec = None
        for (engine, cond), (rows, _meta) in runs.items():
            row = next(r for r in rows if r["id"] == rid)
            if rec is None:
                g = gold_pack(row["gold"])
                rec = {
                    "id": rid,
                    "cat": g["meta"].get("category"),
                    "mode": g["meta"].get("mode"),
                    "digits": g["meta"].get("digits"),
                    "style": g["meta"].get("style"),
                    "gov": g["meta"].get("governorate"),
                    "g": {k: g[k] for k in ("m", "d", "t", "v", "n", "it")},
                    "p": {},
                    "s": {},
                }
            key = run_key(engine, cond)
            rec["p"][key] = pred_pack(row["pred"])
            rec["s"][key] = score_pack(row["score"])
        receipts.append(rec)

    # Per-run totals, computed the same way bench.report does.
    totals = {}
    for (engine, cond), (rows, meta) in runs.items():
        key = run_key(engine, cond)
        t = {}
        for f in ("merchant", "date", "total", "vat"):
            n = sum(1 for r in rows if r["score"][f].get("exact") is not None)
            ex = sum(1 for r in rows if r["score"][f]["exact"])
            nm = sum(1 for r in rows if r["score"][f]["norm"])
            t[f] = {"n": n, "exact": ex, "norm": nm}
        printed = [r for r in rows if not r["score"]["vat"].get("gold_absent")]
        t["vat"]["printed"] = len(printed)
        t["vat"]["printed_exact"] = sum(1 for r in printed if r["score"]["vat"]["exact"])
        tp = sum(r["score"]["items"]["exact"]["tp"] for r in rows)
        pr = sum(r["score"]["items"]["pred_rows"] for r in rows)
        gr = sum(r["score"]["items"]["gold_rows"] for r in rows)
        nt = sum(r["score"]["items"]["norm"]["tp"] for r in rows)
        prec, rec_ = (tp / pr if pr else 0.0), (tp / gr if gr else 0.0)
        nprec, nrec = (nt / pr if pr else 0.0), (nt / gr if gr else 0.0)
        t["items"] = {
            "tp": tp, "pred": pr, "gold": gr,
            "p": round(prec, 4), "r": round(rec_, 4),
            "f1": round(2 * prec * rec_ / (prec + rec_) if prec + rec_ else 0.0, 4),
            "np": round(nprec, 4), "nr": round(nrec, 4),
            "nf1": round(2 * nprec * nrec / (nprec + nrec) if nprec + nrec else 0.0, 4),
        }
        t["n"] = meta["n"]
        t["seconds_per_image"] = meta["seconds_per_image"]
        t["engine"] = meta["engine"]
        t["run_at"] = meta["run_at"]
        t["cpu_count"] = meta["cpu_count"]
        totals[key] = t

    # Showcase receipts: the OCR text each engine produced, the ground-truth
    # lines, and which item rows the scorer matched (its own matcher, so the
    # page cannot disagree with the numbers).
    showcase = []
    for slug, rid in SHOWCASE:
        row = next(r for r in base if r["id"] == rid)
        rec = {
            "slug": slug,
            "id": rid,
            "image": f"examples/failures/{slug}/receipt.jpg",
            "gold_text": row["gold"]["text_lines"],
            "ocr": {},
            "pairs": {},
        }
        for (engine, cond), (rows, _meta) in runs.items():
            key = run_key(engine, cond)
            r = next(x for x in rows if x["id"] == rid)
            rec["ocr"][key] = r["ocr_text"]
            pairs = _match_items(r["pred"].get("items") or [], r["gold"].get("items") or [],
                                 _item_key_exact)
            gold_hit = {gi for gi, _pi in pairs}
            pred_hit = {pi for _gi, pi in pairs}
            rec["pairs"][key] = {
                "g": [1 if i in gold_hit else 0 for i in range(len(r["gold"].get("items") or []))],
                "p": [1 if i in pred_hit else 0 for i in range(len(r["pred"].get("items") or []))],
            }
        showcase.append(rec)

    # A few facts the page states in prose, each read from the files.
    cats = sorted({r["cat"] for r in receipts})
    modes = {}
    for r in receipts:
        modes[r["mode"]] = modes.get(r["mode"], 0) + 1
    digits = {}
    for r in receipts:
        digits[r["digits"]] = digits.get(r["digits"], 0) + 1

    dataset = json.loads((ROOT / "data" / "manifest.json").read_text())
    commit = dataset.get("commit") or dataset.get("revision") or ""
    if isinstance(commit, dict):
        commit = json.dumps(commit)

    out = {
        "n": len(receipts),
        "runs": [{"key": run_key(e, c), "engine": e, "condition": c} for e, c in RUNS],
        "totals": totals,
        "receipts": receipts,
        "showcase": showcase,
        "categories": cats,
        "modes": modes,
        "digits": digits,
        "limits": limits_html(),
        "failures": failures_md(),
        "source": {
            "dataset": "masterofaudio2077/egyptian-receipts-ocr",
            "commit": commit,
            "item_rows": totals["tesseract/prep"]["items"]["gold"],
        },
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("/* Generated by scripts/build_site_data.py from results/*.jsonl. Do not edit. */\n"
                   "window.IYSAL = " + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
