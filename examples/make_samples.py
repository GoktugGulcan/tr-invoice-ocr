# fake e-Fatura / e-İrsaliye samples, every company and number here is made up

import argparse
import random
import sys
from decimal import Decimal
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from trdoc.ids import random_vkn  # noqa: E402

FONTS = [
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
]
FONTS_BOLD = [
    "C:/Windows/Fonts/arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
]

rng = random.Random(7)
SELLER_VKN, CABLE_VKN, BUYER_VKN = random_vkn(rng), random_vkn(rng), random_vkn(rng)
ETTN = "3f1c2a9e-7b64-4d2a-9c51-0e8b6a7d4f21"

INVOICE_ITEMS = [
    ("Paslanmaz Cıvata M8x30", 500, "Adet", Decimal("4.75")),
    ("Alüminyum Profil 40x40", 120, "M", Decimal("86.50")),
    ("Kablo Bağı 300 mm (100'lü)", 40, "Paket", Decimal("62.00")),
    ("İş Eldiveni Nitril", 60, "Çift", Decimal("18.90")),
]
DESPATCH_ITEMS = [
    ("Solar Kablo 6 mm² Siyah", 1000, "M"),
    ("Solar Kablo 6 mm² Kırmızı", 1000, "M"),
    ("MC4 Konnektör Takımı", 250, "Adet"),
    ("Kablo Makarası Ahşap", 4, "Adet"),
]


def tl(value: Decimal) -> str:
    s = f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{s} TL"


def qty(value: int) -> str:
    return f"{value:,}".replace(",", ".")


class Page:
    def __init__(self, doc, regular, bold):
        self.page = doc.new_page(width=595, height=842)
        self.fonts = (regular, bold)
        self.page.insert_font(fontname="r", fontfile=regular)
        self.page.insert_font(fontname="b", fontfile=bold)

    def text(self, x, y, s, size=9, bold=False, color=(0, 0, 0)):
        self.page.insert_text((x, y), s, fontname="b" if bold else "r", fontsize=size, color=color)

    def right(self, x, y, s, size=9, bold=False):
        font = pymupdf.Font(fontfile=self._file(bold))
        self.text(x - font.text_length(s, fontsize=size), y, s, size, bold)

    def line(self, x0, y0, x1, y1, width=0.6):
        self.page.draw_line((x0, y0), (x1, y1), width=width, color=(0.4, 0.4, 0.4))

    def box(self, x0, y0, x1, y1):
        self.page.draw_rect((x0, y0, x1, y1), width=0.6, color=(0.4, 0.4, 0.4))

    def _file(self, bold):
        return self.fonts[1] if bold else self.fonts[0]


def party(p, x, y, lines, tax_office, vkn, sayin=False):
    if sayin:
        p.text(x, y, "SAYIN", bold=True)
        y += 14
    p.text(x, y, lines[0], size=10, bold=True)
    for i, s in enumerate(lines[1:], 1):
        p.text(x, y + 13 * i, s)
    y += 13 * len(lines)
    p.text(x, y, f"Vergi Dairesi: {tax_office}")
    p.text(x, y + 13, f"VKN: {vkn}")
    return y + 13


def header_table(p, x, y, rows):
    p.box(x, y - 12, 560, y + 14 * len(rows) - 6)
    for i, (k, v) in enumerate(rows):
        p.text(x + 6, y + 14 * i, k, bold=True)
        p.text(x + 110, y + 14 * i, v)


def items_table(p, y, columns, rows):
    p.box(35, y - 13, 560, y + 5 + 16 * len(rows))
    p.line(35, y + 4, 560, y + 4)
    for title, cx, align in columns:
        (p.right if align == "r" else p.text)(cx, y, title, size=8, bold=True)
    for r, row in enumerate(rows):
        ry = y + 18 + 16 * r
        for (_, cx, align), value in zip(columns, row):
            (p.right if align == "r" else p.text)(cx, ry, value, size=8.5)
    return y + 5 + 16 * len(rows)


def invoice(doc, fonts):
    p = Page(doc, *fonts)
    p.text(35, 50, "DENEME HIRDAVAT TİCARET LTD. ŞTİ.", size=11, bold=True)
    for i, s in enumerate(
        ["Organize Sanayi Bölgesi 3. Cadde No:12", "Selçuklu / KONYA", "Tel: 0332 000 00 00"]
    ):
        p.text(35, 64 + 13 * i, s)
    p.text(35, 103, "Vergi Dairesi: Selçuk")
    p.text(35, 116, f"VKN: {SELLER_VKN}")
    p.text(400, 55, "e-FATURA", size=20, bold=True, color=(0.1, 0.25, 0.5))

    header_table(
        p,
        330,
        150,
        [
            ("Özelleştirme No", "TR1.2"),
            ("Senaryo", "TICARIFATURA"),
            ("Fatura Tipi", "SATIS"),
            ("Fatura No", "DHT2026000000147"),
            ("Fatura Tarihi", "14.11.2026"),
            ("Düzenleme Saati", "10:42:15"),
        ],
    )
    party(
        p, 35, 160,
        ["TEST ENERJİ ÜRETİM A.Ş.", "Sanayi Mah. Güneş Sok. No:5", "Çumra / KONYA"],
        "Meram", BUYER_VKN, sayin=True,
    )  # fmt: skip
    p.text(35, 262, f"ETTN: {ETTN}", size=8)

    cols = [
        ("Sıra No", 40, "l"), ("Mal Hizmet", 80, "l"), ("Miktar", 290, "r"),
        ("Birim Fiyat", 355, "r"), ("KDV Oranı", 405, "r"), ("KDV Tutarı", 470, "r"),
        ("Mal Hizmet Tutarı", 555, "r"),
    ]  # fmt: skip
    rows, net = [], Decimal(0)
    for i, (name, q, unit, price) in enumerate(INVOICE_ITEMS, 1):
        amount = price * q
        net += amount
        vat = amount * Decimal("0.2")
        rows.append([str(i), name, f"{qty(q)} {unit}", tl(price), "%20", tl(vat), tl(amount)])
    bottom = items_table(p, 300, cols, rows)

    vat = net * Decimal("0.2")
    totals = [
        ("Mal Hizmet Toplam Tutarı", net),
        ("Toplam İskonto", Decimal(0)),
        ("Hesaplanan KDV (%20)", vat),
        ("Vergiler Dahil Toplam Tutar", net + vat),
        ("Ödenecek Tutar", net + vat),
    ]
    y = bottom + 30
    for i, (label, value) in enumerate(totals):
        p.right(450, y + 15 * i, label, bold=i == len(totals) - 1)
        p.right(555, y + 15 * i, tl(value), bold=i == len(totals) - 1)
    p.text(35, y + 100, "Yalnız: On Dokuz Bin Altı Yüz Kırk İki TL Seksen Kuruş", size=8)
    p.text(35, 800, "Bu belge örnek amaçlı üretilmiştir, gerçek bir ticari işleme ait değildir.", size=7)


def despatch(doc, fonts):
    p = Page(doc, *fonts)
    p.text(35, 50, "ÖRNEK KABLO SANAYİ VE TİCARET A.Ş.", size=11, bold=True)
    for i, s in enumerate(["İkitelli OSB Mah. 5. Sokak No:8", "Başakşehir / İSTANBUL"]):
        p.text(35, 64 + 13 * i, s)
    p.text(35, 90, "Vergi Dairesi: İkitelli")
    p.text(35, 103, f"VKN: {CABLE_VKN}")
    p.text(380, 55, "e-İRSALİYE", size=20, bold=True, color=(0.1, 0.25, 0.5))

    header_table(
        p,
        330,
        150,
        [
            ("Senaryo", "TEMELIRSALIYE"),
            ("İrsaliye Tipi", "SEVK"),
            ("İrsaliye No", "KBL2026000000088"),
            ("İrsaliye Tarihi", "18.11.2026"),
            ("Fiili Sevk Tarihi", "19.11.2026"),
        ],
    )
    party(
        p, 35, 160,
        ["TEST ENERJİ ÜRETİM A.Ş.", "Sanayi Mah. Güneş Sok. No:5", "Çumra / KONYA"],
        "Meram", BUYER_VKN, sayin=True,
    )  # fmt: skip
    p.text(35, 262, "Taşıyıcı: Hızlı Lojistik   Araç Plakası: 34 ABC 123   Şoför: Ali Yılmaz", size=8.5)
    p.text(35, 276, f"ETTN: {ETTN.replace('3f1c', '8a2d')}", size=8)

    cols = [("Sıra No", 40, "l"), ("Mal Hizmet", 80, "l"), ("Miktar", 470, "r"), ("Birim", 485, "l")]
    rows = [[str(i), n, qty(q), u] for i, (n, q, u) in enumerate(DESPATCH_ITEMS, 1)]
    items_table(p, 310, cols, rows)
    p.text(35, 800, "Bu belge örnek amaçlı üretilmiştir, gerçek bir ticari işleme ait değildir.", size=7)


def scan(pdf: Path, png: Path, angle: float) -> None:
    from PIL import Image, ImageFilter

    with pymupdf.open(pdf) as doc:
        pix = doc[0].get_pixmap(dpi=150)
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples).convert("L")
    img = img.rotate(angle, expand=True, fillcolor=245, resample=Image.BICUBIC)
    noise = Image.effect_noise(img.size, 18).point(lambda v: v // 6)
    img = Image.blend(img, noise.convert("L"), 0.08).filter(ImageFilter.GaussianBlur(0.6))
    img.save(png, optimize=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--font", help="regular TTF with Turkish glyphs")
    ap.add_argument("--bold-font")
    args = ap.parse_args()
    regular = args.font or next(f for f in FONTS if Path(f).exists())
    bold = args.bold_font or next(f for f in FONTS_BOLD if Path(f).exists())

    out = Path(__file__).resolve().parent
    for name, build in [("e-fatura", invoice), ("e-irsaliye", despatch)]:
        doc = pymupdf.open()
        build(doc, (regular, bold))
        doc.set_metadata({"title": f"Sample {name}", "producer": "trdoc examples"})
        doc.subset_fonts()
        pdf = out / f"{name}.pdf"
        doc.save(pdf, garbage=4, deflate=True)
        scan(pdf, out / f"{name}-scan.png", angle=0.8 if name == "e-fatura" else -0.6)
        print(pdf)
    print(f"seller {SELLER_VKN}  cable {CABLE_VKN}  buyer {BUYER_VKN}")


if __name__ == "__main__":
    main()
