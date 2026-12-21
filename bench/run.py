"""Run an engine over a set and write per-receipt scores.

    python -m bench.run --set hf120 --engines tesseract,paddle --conditions native,prep
"""
import argparse
import json
import os
import platform
import sys
import time
from pathlib import Path

from PIL import Image

from . import __version__
from . import sets
from .extract import extract
from .preprocess import prepare
from .score import score_record

ROOT = Path(__file__).resolve().parent.parent


def get_engine(name, condition):
    if name == "tesseract":
        from .engines.tesseract_engine import Engine
        return Engine()
    if name == "paddle":
        from .engines.paddle_engine import Engine
        return Engine()
    raise SystemExit(f"unknown engine {name!r}")


def oracle_meta():
    return {"engine": "oracle-text", "version": "n/a",
            "note": "parser run on the ground-truth text, no OCR: the extractor's ceiling"}


def _tmp_png(im):
    d = Path(os.environ.get("TMPDIR", "/tmp")) / "receipt-ocr"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{os.getpid()}-{time.time_ns()}.png"
    im.save(p)
    return str(p)


def run_one(engine_name, condition, records, out_dir):
    rows = []
    out_dir.mkdir(parents=True, exist_ok=True)
    if engine_name == "oracle":
        engine, meta, condition = None, oracle_meta(), "gold"
    else:
        engine = get_engine(engine_name, condition)
        meta = engine.describe()
    stem = f"{records[0]['_set']}__{engine_name}__{condition}"
    jl = out_dir / f"{stem}.jsonl"
    done = set()
    if jl.exists():
        for line in jl.read_text().splitlines():
            if line.strip():
                rows.append(json.loads(line))
                done.add(rows[-1]["id"])
        if done:
            print(f"  resuming: {len(done)} rows already in {jl.name}", file=sys.stderr)
    t_start = time.time()
    for i, rec in enumerate(records):
        if rec["id"] in done:
            continue
        t0 = time.time()
        if engine_name == "oracle":
            read = {"lines": rec["text_lines"], "raw": "\n".join(rec["text_lines"])}
        else:
            im = prepare(Image.open(rec["_image_path"]), condition)
            read = engine.read(_tmp_png(im))
        pred = extract(read["lines"])
        secs = time.time() - t0
        row = {"id": rec["id"], "engine": engine_name, "condition": condition,
               "seconds": round(secs, 3), "pred": pred, "gold": rec,
               "score": score_record(pred, rec), "ocr_text": read["raw"]}
        rows.append(row)
        with jl.open("a") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"  [{engine_name}/{condition}] {i+1}/{len(records)} {rec['id']} {secs:.1f}s",
              file=sys.stderr, flush=True)
    total = time.time() - t_start
    payload = {
        "set": records[0]["_set"] if records else None, "n": len(rows),
        "engine": meta, "condition": condition,
        "seconds_total": round(total, 1),
        "seconds_per_image": round(total / max(1, len(rows)), 2),
        "python": platform.python_version(), "platform": platform.platform(),
        "cpu_count": os.cpu_count(), "bench_version": __version__,
        "run_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "argv": sys.argv,
    }
    (out_dir / f"{stem}.meta.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False))
    print(f"wrote {out_dir / stem}.jsonl ({len(rows)} rows, {total:.1f}s)", file=sys.stderr)
    return payload


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--set", required=True, choices=sorted(sets.SETS))
    ap.add_argument("--engines", default="tesseract,paddle")
    ap.add_argument("--conditions", default="native,prep")
    ap.add_argument("--out", default="results")
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args(argv)
    records = sets.load(a.set, a.limit)
    for r in records:
        r["_set"] = a.set
    out_dir = ROOT / a.out
    for eng in [e.strip() for e in a.engines.split(",") if e.strip()]:
        conds = ["gold"] if eng == "oracle" else [c.strip() for c in a.conditions.split(",") if c.strip()]
        for cond in conds:
            print(f"== {eng} / {cond} over {len(records)} receipts", file=sys.stderr)
            run_one(eng, cond, records, out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
