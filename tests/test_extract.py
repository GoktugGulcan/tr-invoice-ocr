from datetime import date
from decimal import Decimal

from trdoc.extract import Document, Item, Party, check, extract


def invoice_rows():
    return [
        [(30, "ACME MAKİNA SAN. LTD. ŞTİ."), (400, "e-FATURA")],
        [(30, "Vergi Dairesi: Kozyatağı")],
        [(30, "VKN: 4540536920")],
        [(30, "SAYIN"), (330, "Fatura No"), (440, "ACM2026000000012")],
        [(30, "Örnek Alıcı A.Ş."), (330, "Fatura Tarihi"), (440, "02.03.2026")],
        [(30, "VKN: 5260181599")],
        [(30, "Sıra No"), (80, "Mal Hizmet"), (260, "Miktar"), (320, "Birim Fiyat"), (420, "Tutar")],
        [(30, "1"), (80, "Rulman 6204"), (260, "10 Adet"), (320, "12,50 TL"), (420, "125,00 TL")],
        [(30, "2"), (80, "Kayış A-42"), (260, "2 Adet"), (320, "40,00 TL"), (420, "80,00 TL")],
        [(300, "Mal Hizmet Toplam Tutarı"), (450, "205,00 TL")],
        [(300, "Hesaplanan KDV (%20)"), (450, "41,00 TL")],
        [(300, "Vergiler Dahil Toplam Tutar"), (450, "246,00 TL")],
        [(300, "Ödenecek Tutar"), (450, "246,00 TL")],
    ]


def test_extract_invoice(page):
    doc = extract([page(invoice_rows())])
    assert doc.kind == "invoice"
    assert doc.number == "ACM2026000000012"
    assert doc.date == date(2026, 3, 2)
    assert doc.seller == Party("ACME MAKİNA SAN. LTD. ŞTİ.", "4540536920", "VKN", "Kozyatağı")
    assert doc.buyer.name == "Örnek Alıcı A.Ş."
    assert doc.buyer.tax_id == "5260181599"
    assert [i.name for i in doc.items] == ["Rulman 6204", "Kayış A-42"]
    first = Item("Rulman 6204", Decimal(10), "Adet", Decimal("12.50"), amount=Decimal("125.00"))
    assert doc.items[0] == first
    assert doc.totals == {
        "net": Decimal("205.00"),
        "vat": Decimal("41.00"),
        "gross": Decimal("246.00"),
        "payable": Decimal("246.00"),
    }
    assert doc.warnings == []


def test_mismatched_totals_are_reported(page):
    rows = invoice_rows()
    rows[9] = [(300, "Mal Hizmet Toplam Tutarı"), (450, "215,00 TL")]
    doc = extract([page(rows)])
    assert any("line amounts add up to 205.00" in w for w in doc.warnings)
    assert any("gross total" in w for w in doc.warnings)


def test_despatch_quantities_with_thousands(page):
    rows = [
        [(30, "KABLO A.Ş."), (400, "e-İRSALİYE")],
        [(30, "VKN: 4540536920")],
        [(30, "SAYIN"), (330, "İrsaliye Tarihi"), (440, "18.11.2026")],
        [(30, "ALICI LTD. ŞTİ.")],
        [(30, "VKN: 5260181599")],
        [(30, "Sıra No"), (80, "Mal Hizmet"), (400, "Miktar"), (470, "Birim")],
        [(30, "1"), (80, "Solar Kablo 6 mm²"), (400, "1.000"), (470, "M")],
        [(30, "2"), (80, "Etiket"), (400, "12,5"), (470, "Kg")],
    ]
    doc = extract([page(rows)])
    assert doc.kind == "despatch"
    assert doc.date == date(2026, 11, 18)
    assert [(i.quantity, i.unit) for i in doc.items] == [(Decimal(1000), "M"), (Decimal("12.5"), "Kg")]


def test_empty_document():
    doc = extract([])
    assert doc.warnings == ["no text found"]


def test_check_flags_missing_fields():
    warnings = check(Document())
    assert "seller tax id not found" in warnings
    assert "document number not found" in warnings


def test_to_dict_is_json_friendly(page):
    import json

    d = extract([page(invoice_rows())]).to_dict()
    assert json.loads(json.dumps(d))["totals"]["payable"] == "246.00"
    assert d["date"] == "2026-03-02"
