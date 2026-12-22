<p align="center">
  <img src="assets/icon.svg" width="104" height="104" alt="Iysal: a receipt with one field pulled out of it">
</p>

<h1 align="center">إيصال · Iysal</h1>

<p align="center"><strong>Per-field OCR accuracy on Egyptian receipts, reported field by field, failures included.</strong></p>

<p align="center"><a href="https://abdelrhmanHasaan.github.io/iysal/"><strong>Open the page</strong></a> &middot; the benchmark with a receipt on screen next to the fields it produced, every miss marked.</p>

<p align="center"><code>32.5 %</code> merchant &middot; <code>28.3 %</code> total &middot; <code>17.1 %</code> line items &mdash; best exact match per field, and the parser's own ceiling on ground-truth text is only 70&ndash;94 % on four of five fields.</p>

<p align="center"><strong>There is no open corpus of real Egyptian receipts, so this measures a proxy.</strong> The receipts are synthetic and rendered, not photographed, and the dataset's own card says its CC-BY-4.0 label is a placeholder that must be checked before reuse.</p>

<p align="center">
  <img src="assets/capture-results.png" alt="Per-field results table printed by bench.report: merchant 32.5% exact, total 28.3%, line items 17.1%">
</p>

---

**What this measures.** There is no open corpus of real Egyptian receipts, so this measures a proxy. The 120 receipts here are synthetic: the shop names, items and prices were written by a language model, the arithmetic was generated so it is always consistent, and the images were **rendered**, not photographed. Nobody's customers' receipts were used and no real merchant appears. That makes the numbers below a measurement of OCR plus field extraction on Egyptian-Arabic receipt *layouts*, not a measurement of how this would do on the receipts in your drawer. Section "What this data is not" is the honest version of that sentence and it matters more than the table.

The benchmark asks one question: on an Egyptian receipt, how often does a local, free OCR engine get each field right — merchant, date, total, VAT, and the line items with quantity and price — and where does it fail. Per field, exact and normalised, never one aggregate.

## Results

<p align="center"><img src="assets/capture-failure.png" alt="One failure receipt: the gold fields beside what tesseract and paddle actually returned"></p>

Produced on one machine (1 vCPU, 1.9 GB RAM, no GPU) by the commands below. Every number is from `results/*.jsonl` in this repo; `python -m bench.report results` regenerates the table from those files.

Cells are **exact / normalised** percentage correct. `oracle/gold` is not an OCR engine: it is the extractor run on the ground-truth text, i.e. the ceiling the parsing stage imposes before any OCR happens.

| field | oracle / gold | paddle / prep | tesseract / native | tesseract / prep |
|---|---|---|---|---|
| merchant | 76.7 / 82.5 | 28.3 / 37.5 | 25.8 / 35.0 | 32.5 / 44.2 |
| date | 100.0 / 100.0 | 11.7 / 16.7 | 31.7 / 45.0 | 32.5 / 43.3 |
| total | 94.2 / 94.2 | 19.2 / 19.2 | 25.8 / 25.8 | 28.3 / 28.3 |
| VAT | 95.0 / 95.0 | 75.8 / 75.8 | 78.3 / 78.3 | 81.7 / 81.7 |
| line items (row F1) | 70.1 / 70.1 | 0.0 / 0.0 | 15.6 / 15.6 | 17.1 / 17.1 |

n = 120 receipts, 439 ground-truth item rows, 4 runs (2 engines x 2 conditions, plus the parser ceiling). Run metadata (engine versions, seconds per image, argv, CPU count) is in `results/*.meta.json`.

Three things the aggregate would have hidden:

* **VAT is the one field everything gets right, and that is an artefact.** Only 28 of the 120 receipts print VAT at all; the other 92 are scored correct when the pipeline correctly reports no VAT. The 92-inflated number is why VAT looks healthy while every field that appears on all 120 receipts sits between 12% and 44%.
* **PaddleOCR's line-item score is 0.0% with 179 predicted rows.** It finds item lines but splits decimal amounts into separate boxes (`35.00` becomes `0 35 0 0`), so no amount ever parses. That is a recognition failure that a single accuracy number would have buried as "poor" rather than "produces nothing usable".
* **Preprocessing the image beats swapping the engine.** Tesseract with a trim-and-upscale step gains more on every field than Tesseract gains from... nothing else available locally; and it beats PaddleOCR on total, date and items by 9 to 17 points. The capture, not the model, is the first-order term.

## Reproduce in three commands

```bash
pip install -r requirements.txt && bash scripts/fetch_models.sh   # engines + Arabic model
python scripts/fetch_data.py                                      # 120 receipts + ground truth
python -m bench.run --set hf120 --engines tesseract,paddle,oracle --conditions native,prep
python -m bench.report results                                    # the table above
```

`fetch_data.py` needs network once (it reads parquet over HTTP with DuckDB). The images are **not** committed: see the licence audit for why. `TESSDATA_PREFIX` must point at the directory `fetch_models.sh` prints; the harness passes it to the `tesseract` subprocess through the environment.

## What this data is

* Source: Hugging Face dataset `masterofaudio2077/egyptian-receipts-ocr`, pinned in `data/manifest.json` to commit `4fe754d44698db91f7c130ef35dfa26eedcc600c`.
* 43 shards, ~50,000 rows total, each shard a category. This benchmark takes 12 shards, fetches 20 rows from each, and keeps 10 per shard by a seeded hash of the row id: **120 receipts, 13 categories** (supermarket, pharmacy, restaurant, cafe, fuel, electricity, instalment, bank slip, greengrocer, bakery, clothing, transit, lab/hospital).
* Image conditions in the set: 44 tight slips, 33 "photo", 33 "small slip on a large page", 10 clean renders.
* Ground truth is exact by construction: the receipt was rendered from a text file, so the text, the item rows, the totals and the field values are the same object. No human annotation, no annotator disagreement, no label noise.
* Egyptian conventions are real: EGP, 14% VAT, service charge, Egyptian mobile formats (`01x…`), governorates, Arabic-Indic and Western digits, thermal and laser print styles, RTL and English-label layouts.

## What this data is not

* **Not photographs.** The renderer applies fade, blur, rotation, perspective, JPEG noise, folds and stamps, but a real crumpled thermal receipt under a phone flash has glare, creases and printer dropouts that this does not have. Expect real-world numbers to be worse, not better.
* **Not real merchants or real prices.** The content was written by a language model; brand names inside item lines may be real, the shops are not. Do not read anything into the prices.
* **Not verified Arabic.** No native speaker reviewed the shop names or dialect. Some are stilted.
* **Not a KIE benchmark.** There is no annotated bounding box for "the total field" that a layout model must find; the harness reads text and applies rules. A layout-aware model would be measured differently.
* **Not a licence you can lean on for the images.** See below.

## Licence audit

| item | licence claimed | what I actually verified | used how |
|---|---|---|---|
| `masterofaudio2077/egyptian-receipts-ocr` (images + text) | CC-BY-4.0 | Card says CC-BY-4.0 **and then says**: "Check the licences of ChatGPT output before reuse; `cc-by-4.0` above is a placeholder." The uploader is an anonymous account and the content is model-written. The images are the uploader's own renders, which they can license; the *text* inside them has the caveat they wrote themselves. | Measured, not redistributed. `fetch_data.py` re-downloads by pinned commit; `.gitignore` excludes `data/images/`. |
| SROIE (ICDAR 2019 Task 3) | research use, sign-up on rrc.cvc.uab.es | Not open: the official distribution needs an account and agreement, and it is **Malaysian English receipts**. The many Hugging Face mirrors declare no licence at all (`darentang/sroie`, `rajistics/sroie`: `license: NONE`), and one declares MIT (`arvindrajan92/sroie_document_understanding`) which it cannot grant over someone else's data. | Rejected. Wrong locale, and the mirrors are exactly the licence laundering this audit exists to catch. |
| `KhalfounMehdi/arabic-latin-invoices-synthetic` | CC-BY-4.0 | Plausible and self-consistent (1.7 GB, synthetic Arabic/Latin/French invoices), but it is **invoices, not receipts**, mostly Latin-script and not Egyptian. | Rejected for this benchmark: wrong object, and it would have doubled the download for a weaker match. |
| Tesseract `ara` model (`tessdata_fast`) | Apache-2.0 | Official `tesseract-ocr` repo, fetched by `scripts/fetch_models.sh`. | Used, downloaded at setup, not vendored. |
| Noto Naskh / Noto Sans Arabic (fonts present on this machine) | OFL-1.1 | Distribution package metadata. | Not shipped; nothing rendered here. |
| `paddleocr` / `paddlepaddle` | Apache-2.0 | Wheel metadata; models downloaded by the library at first use (`arabic_PP-OCRv4_rec`, `Multilingual_PP-OCRv3_det`). | Used as a dependency. |

The failure-example images under `examples/failures/` are the corpus's own renders, reproduced in small number with attribution for review and criticism. If you need a licence you can rely on, delete them and rerun `fetch_data.py`; nothing else in the repo depends on them.

## Failure examples

`examples/failures/` holds three receipts from the measured set, each with the image, `gold.json`, and `tesseract.txt` / `paddle.txt` as the engines actually produced them; `examples/failures.md` walks through each one. Three are illustrated because each is a different mechanism, not because the other kinds do not occur - the taxonomy below comes from the per-receipt rows in `results/*.jsonl`, which cover all 120:

1. **Small slip on a large page** (`transit-*`): the receipt occupies a fifth of the frame. Tesseract returns the barcode as garbage and nothing else; trimming and upscaling is the difference between 0 fields and 3.
2. **A total the label does not name** — `الصافي` (net), `المبلغ` (amount), `Total` on one line with the figure on the next. The rule-based extractor needs a lexicon; the lexicon is where the errors live.
3. **VAT printed as a rate, not an amount** — `ضريبة القيمة المضافة 14%` with the money folded into the total. Nothing can extract a number that is not printed; the parser reports no VAT and is scored wrong.
4. **`الرقم الضريبي`** (tax registration number) sitting one line above the VAT amount. Any keyword rule that matches `ضريبي` extracts a tax ID as the tax.
5. **Two-line item rows** — a narrow thermal slip prints the name, then `code 3 x 90.00` underneath. Single-line-only parsing gets nothing.
6. **Arabic-Indic digits** (`١٣٥٠٫٩٠`) — every downstream rule has to fold them, and Tesseract's `ara` model is noticeably weaker on them than on Western digits.

## Challenges and trade-offs

**The dataset's own ground truth is inconsistent with its images, and that caps the item score.** The corpus records two names per item (`name_ar`, `name_en`); some layouts print the English one. Scoring only the Arabic name marked correct readings as misses, so the scorer accepts either — but even then, printed names sometimes differ from both (the image says `Basbousa`, the gold says `Nut Basbousa`). Roughly a tenth of the item-row misses are the corpus disagreeing with itself, not an engine failing. I chose to keep those receipts in rather than filter to a flattering subset, and to report the artefact rather than tune the gold.

**The parser, not the OCR, is the binding constraint on four of five fields.** Run the extractor on perfect text (`oracle/gold`) and it still misses 6% of totals, 18% of merchants and 30% of item rows. That is the ceiling every engine is measured against, and it means a better engine alone cannot lift this pipeline above ~94/82/70. Rule-based extraction on a fixed lexicon does not generalise across 13 categories of layout; the honest next step is a layout-aware model or a small VLM, not more regexes. I kept the extractor identical across engines so the engine comparison stays clean, which also means the extractor is a shared bottleneck rather than a variable.

**PaddleOCR returns Arabic in visual order.** Its recogniser emits glyphs left-to-right as drawn, so `للحلويات` comes back as `تابولحلل`. Reverse the string and the Arabic is right but every number inside it is mirrored too: a date `18/09/2025` becomes `5202/90/81`, and the benchmark scores 0% on date while the pipeline looks like it read the line. The fix is a two-level reconstruction — reverse the line, then un-reverse each run of digits and Latin — plus, at the box level, flipping runs of number-only boxes back to LTR, because a right-to-left line reverses the order of the numbers even when each number is correct. This is the single most expensive thing I hit and it is invisible in any accuracy number: a wrong answer and an unread line look the same.

**PaddleOCR's decimal splitting makes item amounts unusable, not merely wrong.** `35.00` arrives as `0 35 0` because the recogniser treats the dot as a separator between boxes. 179 predicted item rows, 0 correct. Two engines at similar character accuracy can be worlds apart at the field level, and that gap only shows up when you score fields instead of text.

**Tesseract 4.1.1 with `ara` is a 2020-era model on a 2021 engine.** It does well on clean laser receipts and falls apart on faded thermal slips with Arabic-Indic digits. Tesseract 5 and a fine-tuned recogniser would both beat it; neither is a fair "just install it" baseline on a 1.9 GB machine, so the number here is a floor for Tesseract rather than Tesseract's best.

**Preprocessing is doing more work than the engine choice, and that is a warning about the whole comparison.** The `native` → `prep` step (trim the page margin, scale the long side into 1400–2200 px, autocontrast) moves every Tesseract field up by 3–9 points. That is not a property of Tesseract; it is a statement that these images are mostly white space and sensor. Any benchmark that feeds raw images to both engines measures the engines' internal preprocessing, not their recognition.

**Where the field is hard because of the receipt, not the engine.** Four of these are structural and no model fixes them: VAT printed as a percentage with the amount folded into the total; the label and its amount on different lines, in either order; `الرقم الضريبي` (registration number) adjacent to the tax line; and item names that contain numbers (`كنافة سادة 1/2ك`), which breaks any parser that splits a row on its numeric tail. Add the two-line item layout and the amount-only bank slip and roughly a third of the field failures in this set are layout problems that a better recogniser cannot solve. A human reading the same images gets them; the pipeline fails because it reads a flat sequence of lines and receipts are two-dimensional.

**Exact versus normalised is a real product decision, not a scoring nicety.** `520.0` and `520.00` are the same money and different strings; `الإجمالي` and `الاجمالي` are the same word with different orthography. A booking or ledger system that compares strings will reject a correct read. Reporting both makes the gap visible — merchant gains 7–12 points from folding, dates gain 11–13 from reading `18/09/2025` as a date rather than a string — and it is the reason I did not report one accuracy number.

**Denominators that lie by omission.** VAT is printed on 28 of 120 receipts, so its 75–95% is computed mostly over receipts where "no VAT" is the right answer. Merchant text is missing from 2 receipts. Item rows are 439 over 120 receipts, and precision is scored against predicted rows, which punishes an engine that emits phantom rows and rewards one that emits nothing. Every one of those choices is visible in `results/*.jsonl` and reversible with `bench.report`, which is why the per-receipt rows are committed and not just the summary.

**Cost and scale.** 1 vCPU: Tesseract 0.52 s/image after preprocessing (0.18 s native, because the page-margin crop is most of the work), PaddleOCR 0.15 s/image. 120 receipts is enough to separate engines by 10 points and not enough to separate them by 2. A real evaluation needs 1,000+ receipts, ideally photographed by several people on several phones, and at that point the honest move is to pay for 200 real receipts with consent rather than render 10,000 more.

**The trade-off I would reverse.** I chose a rule-based extractor for transparency: every decision is a line of Python you can read. A learned field classifier on the same OCR text would score higher on items and total and would be impossible to audit line by line. For a benchmark whose job is to compare engines, readable rules are the right call; for a product, they are not.

## Layout

```
bench/normalize.py        Arabic folding, digit folding, number and date parsing
bench/extract.py          rule-based field extraction, shared by every engine
bench/score.py            exact and normalised per-field scoring
bench/preprocess.py       trim + scale (the "prep" condition)
bench/engines/            tesseract (subprocess), paddleocr (in-process)
bench/run.py              run an engine over a set -> results/*.jsonl + .meta.json
bench/report.py           results/*.jsonl -> the table above
scripts/fetch_data.py     pull the 120 receipts + ground truth
scripts/fetch_models.sh   Tesseract `ara`/`eng` models
data/manifest.json        pinned commit, shard list, kept row ids, image hashes
results/                  per-receipt scores, run metadata, summary.md
examples/failures/        three receipts with each engine's actual output
```

Code is MIT (`LICENSE`). The data is not mine to license; see the audit.
