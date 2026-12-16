from datetime import date
from decimal import Decimal

import pytest

from trdoc.text import find_amounts, fold, parse_amount, parse_date


def test_fold_handles_dotted_i():
    assert fold("İRSALİYE") == fold("irsaliye") == fold("IRSALIYE".lower()) == "irsaliye"
    assert fold("Ödenecek Tutarı") == "odenecek tutari"
    assert fold("ŞTİ") == "sti"


@pytest.mark.parametrize(
    "text, expected",
    [
        ("19.642,80 TL", Decimal("19642.80")),
        ("Toplam: 4,75", Decimal("4.75")),
        ("1.234.567,00", Decimal("1234567.00")),
        ("-12,50 TL", Decimal("-12.50")),
        ("no amount here 2026", None),
    ],
)
def test_parse_amount(text, expected):
    assert parse_amount(text) == expected


def test_find_amounts_ignores_dates_and_ids():
    line = "14.11.2026  500 Adet  4,75 TL  %20  475,00 TL  2.375,00 TL"
    assert find_amounts(line) == [Decimal("4.75"), Decimal("475.00"), Decimal("2375.00")]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Fatura Tarihi: 14.11.2026", date(2026, 11, 14)),
        ("5/1/2026", date(2026, 1, 5)),
        ("3 Ağustos 2026", date(2026, 8, 3)),
        ("31.02.2026", None),
        ("nothing", None),
    ],
)
def test_parse_date(text, expected):
    assert parse_date(text) == expected
