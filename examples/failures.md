# Failure examples

Three receipts from the measured set, chosen because each fails for a different reason. Each directory holds `receipt.jpg` (the corpus render), `gold.json` (the exact ground truth the render was made from), and `tesseract.txt` / `paddle.txt` (what each engine actually returned for the `prep` condition).

## The receipt is a fifth of the frame

`page-mode-receipt` - `cafe-0000171` (cafe, mode `page`, digits `latin`)

| field | ground truth | tesseract (prep) | paddleocr (prep) |
|---|---|---|---|
| merchant | عصائر عماد | عمائر_صاد | PAID |
| date | 2024-02-12 | - | - |
| total | 276.00 | 276.0 | - |
| VAT | 0.0 | - | - |
| item rows found | 3 | 1 | 0 |

mode `page`: the slip sits on a large white page, so at native resolution the body text is a few pixels tall. Tesseract native returns almost nothing; after trim-and-upscale it finds the total but reads the shop as `عمائر_صاد` for `عصائر عماد` and finds 1 of 3 item rows. PaddleOCR, which does its own internal resize, returns `PAID` as the merchant and no total at all - a purple PAID stamp is drawn straight across the shop-name line, and the recogniser reads the stamp instead of the print under it. Nothing here is a model-quality question: the information is there, the frame is mostly desk.

![page-mode-receipt](failures/page-mode-receipt/receipt.jpg)

## The total is printed but the label is not a word the rules know

`unlabelled-total` - `bakery_sweets-0000183` (bakery_sweets, mode `page`, digits `latin`)

| field | ground truth | tesseract (prep) | paddleocr (prep) |
|---|---|---|---|
| merchant | ورثة عبدالسلام للحلويات الشرقية | ورنة عبدالسلام للحلويات الشرفية | رنة عبدالسلام للحلوبات الشرفية |
| date | 2024-07-17 | - | - |
| total | 1350.90 | - | - |
| VAT | 165.9 | - | - |
| item rows found | 4 | 0 | 0 |

Ground truth total is 1350.90 on `الإجمالي النهائي`. Tesseract reads `الاحمالي النهانزي` (two letters wrong) and misses; PaddleOCR reads the Arabic but its digits are separated into boxes, so no amount parses. On the same receipt with perfect text the extractor does find 1350.90, which is how you can tell this is an OCR failure and not a parser failure. The parser's own misses look different: they come from labels like `الصافي` or `المبلغ` that the lexicon does not contain.

![unlabelled-total](failures/unlabelled-total/receipt.jpg)

## Item rows are two lines, and the amount is written in Arabic-Indic digits

`two-line-items` - `bakery_sweets-0000188` (bakery_sweets, mode `tight`, digits `indic`)

| field | ground truth | tesseract (prep) | paddleocr (prep) |
|---|---|---|---|
| merchant | أولاد شوقي للحلويات الشرقية | أو لاد شوقي للحلويات الشرقية | أو لاد شوقي للحلويا الشرقية |
| date | 21/01/25 | 2025-01-21 | 2025-01-21 |
| total | 240.54 | - | - |
| VAT | 29.54 | 29.54 | - |
| item rows found | 4 | 4 | 1 |

A narrow thermal slip prints the item name, then `code 3 x 90.00` underneath, and this shop prints amounts as `١٣٥٠٫٩٠`. Tesseract loses the decimal separators and most of the Arabic-Indic digits; PaddleOCR keeps the Arabic and drops the separators. The extractor has a two-line rule, but it never gets a usable numeric tail to fire on. This is the case where the receipt's layout and its numeral system both fight the pipeline at once.

![two-line-items](failures/two-line-items/receipt.jpg)
