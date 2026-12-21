| field | oracle / gold | paddle / prep | tesseract / native | tesseract / prep |
|---|---|---|---|---|
| merchant | 76.7 / 82.5 | 28.3 / 37.5 | 25.8 / 35.0 | 32.5 / 44.2 |
| date | 100.0 / 100.0 | 11.7 / 16.7 | 31.7 / 45.0 | 32.5 / 43.3 |
| total | 94.2 / 94.2 | 19.2 / 19.2 | 25.8 / 25.8 | 28.3 / 28.3 |
| VAT | 95.0 / 95.0 | 75.8 / 75.8 | 78.3 / 78.3 | 81.7 / 81.7 |
| line items (row F1) | 70.1 / 70.1 | 0.0 / 0.0 | 15.6 / 15.6 | 17.1 / 17.1 |

oracle/gold: n=120 s/img=0.01 item rows gold=439 pred=428 vat_absent=92
paddle/prep: n=120 s/img=0.15 item rows gold=439 pred=179 vat_absent=92
tesseract/native: n=120 s/img=0.18 item rows gold=439 pred=240 vat_absent=92
tesseract/prep: n=120 s/img=0.52 item rows gold=439 pred=263 vat_absent=92
