from __future__ import annotations

import re
import unicodedata
from datetime import date
from decimal import Decimal, InvalidOperation

MONTHS = {
    "ocak": 1, "subat": 2, "mart": 3, "nisan": 4, "mayis": 5, "haziran": 6,
    "temmuz": 7, "agustos": 8, "eylul": 9, "ekim": 10, "kasim": 11, "aralik": 12,
}  # fmt: skip

AMOUNT = re.compile(r"(?<![\d.,])-?\d{1,3}(?:\.\d{3})*,\d{2}(?![\d,])|(?<![\d.,])-?\d+,\d{2}(?![\d,])")
NUMERIC_DATE = re.compile(r"(?<!\d)(\d{1,2})[./-](\d{1,2})[./-](\d{4})(?!\d)")
WORD_DATE = re.compile(r"(?<!\d)(\d{1,2})\s+([a-z]+)\s+(\d{4})(?!\d)")


def fold(text: str) -> str:
    # OCR often reads "İ" as "i" and drops dots, so compare on a plain ASCII form
    text = text.replace("İ", "i").replace("I", "ı").lower().replace("ı", "i")
    text = unicodedata.normalize("NFKD", text)
    return "".join(c for c in text if not unicodedata.combining(c))


def parse_amount(text: str) -> Decimal | None:
    m = AMOUNT.search(text)
    if not m:
        return None
    try:
        return Decimal(m.group(0).replace(".", "").replace(",", "."))
    except InvalidOperation:
        return None


def find_amounts(text: str) -> list[Decimal]:
    return [Decimal(m.replace(".", "").replace(",", ".")) for m in AMOUNT.findall(text)]


def parse_date(text: str) -> date | None:
    m = NUMERIC_DATE.search(text)
    if m:
        day, month, year = (int(g) for g in m.groups())
        return _safe_date(year, month, day)
    m = WORD_DATE.search(fold(text))
    if m and m.group(2) in MONTHS:
        return _safe_date(int(m.group(3)), MONTHS[m.group(2)], int(m.group(1)))
    return None


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None
