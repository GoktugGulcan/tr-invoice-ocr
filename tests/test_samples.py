from datetime import date
from decimal import Decimal

import pytest

from trdoc import parse

INVOICE = {
    "kind": "invoice",
    "number": "DHT2026000000147",
    "date": date(2026, 11, 14),
    "ettn": "3f1c2a9e-7b64-4d2a-9c51-0e8b6a7d4f21",
    "seller": "5260181599",
    "buyer": "1860913903",
    "items": 4,
    "payable": Decimal("19642.80"),
}
DESPATCH = {
    "kind": "despatch",
    "number": "KBL2026000000088",
    "date": date(2026, 11, 18),
    "ettn": "8a2d2a9e-7b64-4d2a-9c51-0e8b6a7d4f21",
    "seller": "0830166136",
    "buyer": "1860913903",
    "items": 4,
    "payable": None,
}


def assert_matches(doc, expected):
    assert doc.kind == expected["kind"]
    assert doc.number == expected["number"]
    assert doc.date == expected["date"]
    assert doc.ettn == expected["ettn"]
    assert doc.seller.tax_id == expected["seller"]
    assert doc.buyer.tax_id == expected["buyer"]
    assert len(doc.items) == expected["items"]
    assert doc.totals.get("payable") == expected["payable"]
    assert doc.warnings == []


@pytest.mark.parametrize("name, expected", [("e-fatura", INVOICE), ("e-irsaliye", DESPATCH)])
def test_pdf_text_layer(examples, name, expected):
    doc = parse(examples / f"{name}.pdf")
    assert doc.source == "text"
    assert_matches(doc, expected)


@pytest.mark.ocr
@pytest.mark.parametrize("name, expected", [("e-fatura", INVOICE), ("e-irsaliye", DESPATCH)])
def test_scanned_image(examples, name, expected):
    doc = parse(examples / f"{name}-scan.png")
    assert doc.source == "ocr"
    assert_matches(doc, expected)


@pytest.mark.ocr
def test_pdf_forced_ocr(examples):
    doc = parse(examples / "e-fatura.pdf", engine="ocr")
    assert doc.source == "ocr"
    assert_matches(doc, INVOICE)
    assert doc.items[1].quantity == 120
    assert doc.items[1].amount == Decimal("10380.00")


def test_unknown_engine(examples):
    with pytest.raises(ValueError):
        parse(examples / "e-fatura.pdf", engine="tesseract")


def test_image_without_ocr(examples):
    with pytest.raises(ValueError):
        parse(examples / "e-fatura-scan.png", engine="text")
