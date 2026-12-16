# trdoc

Pulls the useful fields out of Turkish **e-Fatura** and **e-İrsaliye** documents: document number, date,
ETTN, seller and buyer with their VKN, the line items table and the totals. It works on digital PDFs and
on scanned or photographed pages, and it checks the result before handing it back.

[![CI](https://github.com/GoktugGulcan/tr-invoice-ocr/actions/workflows/ci.yml/badge.svg)](https://github.com/GoktugGulcan/tr-invoice-ocr/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%E2%80%933.13-blue)
![License](https://img.shields.io/badge/license-MIT-green)

<img src="examples/e-fatura-scan.png" width="420" align="right" alt="Sample scanned e-Fatura">

```text
$ trdoc extract examples/e-fatura-scan.png
e-fatura-scan.png  [e-Fatura, ocr]
  number   DHT2026000000147
  date     14.11.2026
  seller   DENEME HIRDAVAT TICARET LTD. ŞTI.  (5260181599)
  buyer    TEST ENERJI ÜRETÍM A.Ş.  (1860913903)
  items    4
    - Paslanmaz Civata M8x30          500 Adet    2.375,00 TL
    - Alüminyum Profil 40x40             120 M   10.380,00 TL
    - Kablo Bağı 300 mm (100'lü)      40 Paket    2.480,00 TL
    - Iş Eldiveni Nitril               60 Çift    1.134,00 TL
  net      16.369,00 TL
  vat      3.273,80 TL
  payable  19.642,80 TL
  checks   ok
```

The sample on the right is a noisy, slightly rotated scan. It takes about 3 seconds on a laptop CPU,
with no GPU and no cloud API.

<br clear="right">

## Why

Accounting and purchasing teams still re-type supplier invoices and despatch notes into their ERP, often
from a printout or a phone photo. Generic OCR gives you a wall of text; what you need is the number, the
tax IDs, the quantities and the totals in the right fields, plus a warning when something does not add
up. trdoc does that for the GİB e-document layout that every Turkish supplier prints.

## How it works

1. **Read.** If a PDF has a text layer, words come straight from it with [PyMuPDF](https://pymupdf.readthedocs.io).
   Scans, photos and image-only PDFs go through [RapidOCR](https://github.com/RapidAI/RapidOCR)
   (PP-OCR models on ONNX Runtime) with the Turkish recognizer.
2. **Lay out.** Text boxes are de-skewed and grouped into lines by position, so the table rows and the
   `label: value` pairs keep their geometry.
3. **Extract.**
   - The document number is matched against the GİB format: 3 characters, the year, then 9 digits.
   - Dates are read from the "Fatura/İrsaliye Tarihi" label.
   - Seller and buyer are the blocks above and below `SAYIN`.
   - Tax IDs are only accepted if their **VKN or TCKN checksum** is valid, so phone numbers and other
     long numbers are ignored.
   - The items table is found by its header row (`Mal Hizmet`, `Miktar`, …), and every cell is assigned
     to a column by horizontal overlap.
4. **Check.** Once the fields are extracted, the result is checked:
   - the line amounts must add up to the net total;
   - net minus discount plus VAT must equal the gross total;
   - quantity × unit price must equal each line amount.

   Any mismatch is returned as a warning instead of being silently accepted.

All matching is done on a folded form of the text: lower-cased and without diacritics, with the dotted
and dotless i normalised. This matters because OCR often reads `İ` as `i` or `I`.

## Install

```bash
pip install git+https://github.com/GoktugGulcan/tr-invoice-ocr
```

The OCR models ship with RapidOCR, so nothing is downloaded at run time.

## Usage

```bash
trdoc extract invoice.pdf                       # readable summary
trdoc extract invoice.pdf --json                # full result as JSON
trdoc extract inbox/ --csv docs.csv --items-csv items.csv   # a whole folder to CSV
trdoc extract scan.jpg --engine ocr --strict    # exit 1 if any check fails
trdoc vkn 4540536920 10000000146                # validate tax IDs
```

`--engine` takes three values:

| Value | What it does |
|---|---|
| `auto` (default) | Uses the PDF text layer when there is one, otherwise runs OCR |
| `text` | Never runs OCR |
| `ocr` | Always runs OCR |

Exit codes:

| Code | Meaning |
|---|---|
| `0` | Success |
| `1` | A check failed (only with `--strict`) or a tax ID is invalid |
| `2` | A file could not be read |

### As a library

```python
from trdoc import parse

doc = parse("e-fatura.pdf")
doc.number            # 'DHT2026000000147'
doc.seller.tax_id     # '5260181599'
doc.totals["payable"] # Decimal('19642.80')
doc.items[0]          # Item(name='Paslanmaz Cıvata M8x30', quantity=Decimal('500'), unit='Adet', ...)
doc.warnings          # [] when every check passes
doc.to_dict()         # JSON-ready
```

Amounts are `Decimal`, never float.

## Samples

[`examples/`](examples) holds two generated documents, an e-Fatura and an e-İrsaliye. Each comes both as a
digital PDF and as a degraded scan. All company names and numbers in them are made up; the VKNs are random
numbers with a valid checksum. Rebuild them with `python examples/make_samples.py`.

## Limitations

- It is built for the standard GİB print layout. Free-form invoices with no `Mal Hizmet` and `Miktar` header
  will still give you the header fields and totals, but no line items.
- Items that wrap onto two lines are read as two items.
- Handwriting is not supported.
- The output keeps what OCR read. If a scan says `ÜRETÍM`, so will the result: only the matching is
  normalised, not the values.

## Development

```bash
pip install -e ".[dev]"
pytest              # 43 tests; the OCR ones are marked `ocr`
pytest -m "not ocr" # fast run, no OCR
ruff check . && ruff format --check .
```

## License

MIT
