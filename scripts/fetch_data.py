"""Fetch the hf120 set from Hugging Face into data/.

Nothing is committed from this dataset except the ground truth and the
manifest: the dataset card calls its own CC-BY-4.0 a placeholder, so this repo
does not redistribute the images (see the licence audit in the README).

    python scripts/fetch_data.py
"""
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

import duckdb

DATASET = "masterofaudio2077/egyptian-receipts-ocr"
REVISION_PIN = None  # resolved to a commit sha at fetch time and recorded
SEED = "receipt-ocr-v1"
PER_SHARD_FETCH = 20
PER_SHARD_KEEP = 10

# Twelve shards chosen to cover the categories a person actually photographs:
# groceries, pharmacy, restaurant, fuel, utility bills, instalments, a bank
# slip, a greengrocer, a bakery, transit, a cafe/clinic and clothing.
SHARDS = [
    "r-9b731af630",  # supermarket, taxi
    "r-5c2c4de2de",  # pharmacy, print/copy
    "r-5e571a669f",  # restaurant
    "r-e82067f3cc",  # fuel, furniture
    "r-4b95c5b4f5",  # electricity, electronics
    "r-7420b61d20",  # instalment, lab/hospital
    "r-79f3624d9d",  # bank slip, baqala
    "r-b6deef1879",  # greengrocer, handwritten
    "r-f304891a21",  # bakery/sweets, bank slip
    "r-6367e84fea",  # transit, water/gas
    "r-3e60856158",  # cafe, clinic
    "r-00883e8047",  # clothing
]

ROOT = Path(__file__).resolve().parent.parent
IMAGES = ROOT / "data" / "images"
GOLD = ROOT / "data" / "gold_hf120.jsonl"
MANIFEST = ROOT / "data" / "manifest.json"


def url_for(shard):
    rev = REVISION_PIN or "main"
    return f"https://huggingface.co/datasets/{DATASET}/resolve/{rev}/data/{shard}.parquet"


def dataset_revision():
    req = urllib.request.Request(f"https://huggingface.co/api/datasets/{DATASET}",
                                 headers={"User-Agent": "receipt-ocr-bench"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read()).get("sha")


def rank(rid):
    return hashlib.sha256((SEED + rid).encode()).hexdigest()


def gold_from_row(row, image_name):
    text = row["text"] or ""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    fields = json.loads(row["fields"] or "{}")
    receipt = json.loads(row["receipt"] or "{}")
    style = json.loads(row["style"] or "{}")
    items = []
    for it in receipt.get("items") or []:
        items.append({
            "name": it.get("name_ar") or it.get("name_en") or "",
            "name_en": it.get("name_en"),
            "qty": it.get("qty"),
            "unit_price": it.get("unit_price"),
            "amount": it.get("amount"),
        })
    vat = receipt.get("vat")
    return {
        "id": row["id"],
        "image": image_name,
        "text_lines": lines,
        "merchant": {"raw": (fields.get("merchant") or {}).get("text", "")},
        "date": {"raw": (fields.get("date") or {}).get("text", ""),
                 "iso": _iso((fields.get("date") or {}).get("text", ""))},
        "total": {"raw": (fields.get("total") or {}).get("text", ""),
                  "value": receipt.get("total")},
        "vat": {"raw": None, "value": vat},
        "items": items,
        "meta": {"category": row["category"], "kind": row["kind"],
                 "governorate": row["governorate"], "mode": style.get("mode"),
                 "digits": receipt.get("digits"), "style": style.get("style")},
    }


def _iso(s):
    sys.path.insert(0, str(ROOT))
    from bench.normalize import iso_date
    return iso_date(s)


def main():
    rev = dataset_revision()
    print(f"dataset revision: {rev}")
    IMAGES.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("LOAD httpfs;")
    records, manifest = [], {"dataset": DATASET, "revision": rev, "seed": SEED,
                             "per_shard_fetch": PER_SHARD_FETCH, "per_shard_keep": PER_SHARD_KEEP,
                             "shards": [], "note": "images are fetched, not redistributed"}
    for shard in SHARDS:
        url = url_for(shard)
        print(f"  {shard} ...", flush=True)
        rows = con.execute(
            "SELECT id, image.bytes AS img, text, fields, receipt, style, category, kind, governorate "
            f"FROM read_parquet('{url}') ORDER BY id LIMIT {PER_SHARD_FETCH}").fetchall()
        cols = ["id", "img", "text", "fields", "receipt", "style", "category", "kind", "governorate"]
        fetched = [dict(zip(cols, r)) for r in rows]
        keep = sorted(fetched, key=lambda r: rank(r["id"]))[:PER_SHARD_KEEP]
        sha = hashlib.sha256()
        for r in keep:
            name = r["id"].replace("/", "_") + ".jpg"
            (IMAGES / name).write_bytes(r["img"])
            sha.update(r["img"])
            records.append(gold_from_row(r, name))
        manifest["shards"].append({"shard": shard, "url": url,
                                   "rows_fetched": len(fetched), "rows_kept": len(keep),
                                   "kept_ids": [r["id"] for r in keep],
                                   "sha256_of_kept_images": sha.hexdigest()})
    records.sort(key=lambda r: r["id"])
    GOLD.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n")
    MANIFEST.write_text(json.dumps(manifest, indent=1, ensure_ascii=False))
    print(f"wrote {len(records)} gold records -> {GOLD}")
    print(f"images -> {IMAGES}")


if __name__ == "__main__":
    main()
