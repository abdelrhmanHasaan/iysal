"""Load a benchmark set: gold records plus their images."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SETS = {
    "hf120": {"gold": "data/gold_hf120.jsonl", "images": "data/images"},
    "own24": {"gold": "data_own/gold.jsonl", "images": "data_own/images"},
}


def load(name, limit=None):
    if name not in SETS:
        raise SystemExit(f"unknown set {name!r}; known: {', '.join(SETS)}")
    spec = SETS[name]
    gold_path = ROOT / spec["gold"]
    if not gold_path.exists():
        raise SystemExit(f"{gold_path} missing - run scripts/fetch_data.py first")
    recs = [json.loads(l) for l in gold_path.read_text().splitlines() if l.strip()]
    for r in recs:
        r["_image_path"] = str(ROOT / spec["images"] / r["image"])
    if limit:
        recs = recs[:limit]
    return recs
