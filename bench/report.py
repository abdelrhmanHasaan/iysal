"""Turn results/*.jsonl into the results table.

    python -m bench.report results
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

FIELDS = ("merchant", "date", "total", "vat", "items")
NAMES = {"merchant": "merchant", "date": "date", "total": "total",
         "vat": "VAT", "items": "line items (row F1)"}


def load(results_dir):
    runs = {}
    for p in sorted(Path(results_dir).glob("*.jsonl")):
        engine, cond = p.stem.split("__")[1:]
        meta_p = p.with_suffix(".meta.json")
        meta = json.loads(meta_p.read_text()) if meta_p.exists() else {}
        rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
        runs[(engine, cond)] = (rows, meta)
    return runs


def summarise(rows):
    out = {}
    for f in ("merchant", "date", "total", "vat"):
        n = ex = nm = 0
        for r in rows:
            s = r["score"][f]
            if s.get("exact") is None:
                continue
            n += 1
            ex += bool(s["exact"])
            nm += bool(s["norm"])
        out[f] = {"n": n, "exact": ex, "norm": nm}
    it = defaultdict(int)
    for r in rows:
        s = r["score"]["items"]
        it["gold"] += s["gold_rows"]
        it["pred"] += s["pred_rows"]
        for tag in ("exact", "norm"):
            it[f"{tag}_tp"] += s[tag]["tp"]
        it["name_matched"] += s["name_matched"]
        it["qty_ok"] += s["qty_ok"]
        it["price_ok"] += s["price_ok"]
    g, p = it["gold"], it["pred"]
    for tag in ("exact", "norm"):
        tp = it[f"{tag}_tp"]
        prec = tp / p if p else 0.0
        rec = tp / g if g else 0.0
        it[f"{tag}_p"], it[f"{tag}_r"] = prec, rec
        it[f"{tag}_f1"] = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    out["items"] = dict(it)
    return out


def pct(x, n):
    return f"{100.0 * x / n:.1f}" if n else "-"


def table(runs, fields=FIELDS):
    lines = ["| field | " + " | ".join(f"{e} / {c}" for (e, c) in runs) + " |",
             "|---" * (len(runs) + 1) + "|"]
    for f in fields:
        cells = []
        for key in runs:
            rows, _ = runs[key]
            s = summarise(rows)[f]
            if f == "items":
                cells.append(f"{100*s['exact_f1']:.1f} / {100*s['norm_f1']:.1f}")
            else:
                cells.append(f"{pct(s['exact'], s['n'])} / {pct(s['norm'], s['n'])}")
        lines.append(f"| {NAMES[f]} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main(argv):
    d = argv[1] if len(argv) > 1 else "results"
    runs = load(d)
    if not runs:
        print(f"no results in {d}", file=sys.stderr)
        return 1
    print(table(runs))
    print()
    for (e, c), (rows, meta) in runs.items():
        s = summarise(rows)
        absent = sum(1 for r in rows if r["score"]["vat"].get("gold_absent"))
        print(f"{e}/{c}: n={meta.get('n')} s/img={meta.get('seconds_per_image')} "
              f"item rows gold={s['items']['gold']} pred={s['items']['pred']} vat_absent={absent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
