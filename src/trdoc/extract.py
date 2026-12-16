from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import date
from decimal import Decimal

from .ids import find_tax_ids
from .reader import Chunk, Line, Page
from .text import find_amounts, fold, parse_amount, parse_date

DOC_NUMBER = re.compile(r"(?<![A-Z0-9])([A-Z0-9]{3}20\d{2}\d{9})(?![0-9])")
ETTN = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)
COMPANY = re.compile(r"\b(a\.?s|ltd|sti|tic|san|holding|koop)\b\.?")
QUANTITY = re.compile(r"^(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))?\s*(.*)$")

TOTALS = {
    "net": ["mal hizmet toplam", "ara toplam", "toplam tutar (kdv haric)"],
    "discount": ["toplam iskonto", "iskonto"],
    "vat": ["hesaplanan kdv", "toplam kdv", "kdv tutari"],
    "gross": ["vergiler dahil toplam", "genel toplam"],
    "payable": ["odenecek tutar", "odenecek toplam"],
}

COLUMNS = {
    "index": ["sira no", "sira", "no"],
    "name": ["mal hizmet", "aciklama", "urun", "malzeme"],
    "quantity": ["miktar"],
    "unit": ["birim"],
    "unit_price": ["birim fiyat"],
    "vat_rate": ["kdv orani"],
    "vat_amount": ["kdv tutari"],
    "amount": ["mal hizmet tutari", "tutar", "toplam"],
}


@dataclass
class Party:
    name: str | None = None
    tax_id: str | None = None
    tax_id_type: str | None = None
    tax_office: str | None = None


@dataclass
class Item:
    name: str
    quantity: Decimal | None = None
    unit: str | None = None
    unit_price: Decimal | None = None
    vat_rate: int | None = None
    vat_amount: Decimal | None = None
    amount: Decimal | None = None


@dataclass
class Document:
    kind: str | None = None
    number: str | None = None
    date: date | None = None
    ettn: str | None = None
    seller: Party = field(default_factory=Party)
    buyer: Party = field(default_factory=Party)
    items: list[Item] = field(default_factory=list)
    totals: dict[str, Decimal] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    source: str | None = None

    def to_dict(self) -> dict:
        return _jsonable(asdict(self))


def extract(pages: list[Page]) -> Document:
    lines = [line for page in pages for line in page.lines]
    doc = Document(source=pages[0].source if pages else None)
    if not lines:
        doc.warnings.append("no text found")
        return doc

    folded = [fold(line.text) for line in lines]
    full = "\n".join(folded)
    doc.kind = _kind(full)
    doc.number = _number(lines)
    doc.date = _labelled_date(lines, folded, doc.kind)
    m = ETTN.search("\n".join(line.text for line in lines))
    doc.ettn = m.group(0).lower() if m else None
    doc.seller, doc.buyer = _parties(lines, folded)
    doc.items = _items(lines, folded)
    doc.totals = _totals(lines, folded)
    doc.warnings += check(doc)
    return doc


def check(doc: Document) -> list[str]:
    warnings = []
    for role, party in (("seller", doc.seller), ("buyer", doc.buyer)):
        if party.tax_id is None:
            warnings.append(f"{role} tax id not found")
    if doc.number is None:
        warnings.append("document number not found")
    if doc.date is None:
        warnings.append("document date not found")

    t = doc.totals
    amounts = [i.amount for i in doc.items if i.amount is not None]
    if amounts and "net" in t and sum(amounts) != t["net"]:
        warnings.append(f"line amounts add up to {sum(amounts)}, net total says {t['net']}")
    if {"net", "vat", "gross"} <= t.keys():
        expected = t["net"] - t.get("discount", Decimal(0)) + t["vat"]
        if abs(expected - t["gross"]) > Decimal("0.02"):
            warnings.append(f"net + vat = {expected}, gross total says {t['gross']}")
    for i, item in enumerate(doc.items, 1):
        if not (item.quantity and item.unit_price and item.amount is not None):
            continue
        if abs(item.quantity * item.unit_price - item.amount) > Decimal("0.02"):
            warnings.append(f"line {i}: quantity x price != amount")
    return warnings


def _kind(full: str) -> str | None:
    if "irsaliye" in full:
        return "despatch"
    if "fatura" in full:
        return "invoice"
    return None


def _number(lines: list[Line]) -> str | None:
    for line in lines:
        for chunk in line.chunks:
            m = DOC_NUMBER.search(chunk.text.upper())
            if m:
                return m.group(1)
    return None


def _labelled_date(lines, folded, kind) -> date | None:
    label = "irsaliye tarihi" if kind == "despatch" else "fatura tarihi"
    for line, text in zip(lines, folded):
        if label in text:
            found = parse_date(_after(line, label))
            if found:
                return found
    for line in lines:
        found = parse_date(line.text)
        if found:
            return found
    return None


def _after(line: Line, label: str) -> str:
    # value is either later in the same chunk or in the chunks to its right
    for i, chunk in enumerate(line.chunks):
        text = fold(chunk.text)
        if label in text:
            rest = chunk.text[text.index(label) + len(label) :]
            return " ".join([rest] + [c.text for c in line.chunks[i + 1 :]])
    return line.text


def _parties(lines, folded) -> tuple[Party, Party]:
    sayin = next((i for i, t in enumerate(folded) if re.search(r"\bsayin\b", t)), None)
    ids = []
    for i, line in enumerate(lines):
        for chunk in line.chunks:
            for value, kind in find_tax_ids(chunk.text):
                ids.append((i, chunk, value, kind))

    seller, buyer = Party(), Party()
    if sayin is not None:
        sayin_x = _chunk_with(lines[sayin], "sayin").x0
        before = [x for x in ids if x[0] < sayin]
        after = [x for x in ids if x[0] >= sayin and abs(x[1].x0 - sayin_x) < 80]
    else:
        before, after = ids[:1], ids[1:2]
    if before:
        seller = _party(lines, folded, before[0], top=0)
    if after:
        buyer = _party(lines, folded, after[0], top=sayin + 1 if sayin is not None else 0)
    return seller, buyer


def _party(lines, folded, found, top: int) -> Party:
    row, chunk, value, kind = found
    party = Party(tax_id=value, tax_id_type=kind)
    column = [
        (i, c)
        for i in range(top, row + 1)
        for c in lines[i].chunks
        if abs(c.x0 - chunk.x0) < 3 * chunk.height
    ]
    for _, c in column:
        text = fold(c.text)
        if party.name is None and COMPANY.search(text):
            party.name = c.text.strip()
        if "vergi dairesi" in text:
            party.tax_office = c.text.split(":", 1)[-1].strip() or None
    if party.name is None and column:
        party.name = column[0][1].text.strip()
    return party


def _chunk_with(line: Line, needle: str) -> Chunk:
    return next(c for c in line.chunks if needle in fold(c.text))


def _totals(lines, folded) -> dict[str, Decimal]:
    totals: dict[str, Decimal] = {}
    for line, text in zip(lines, folded):
        for key, labels in TOTALS.items():
            if key in totals or not any(text.lstrip().startswith(lbl) for lbl in labels):
                continue
            amounts = find_amounts(line.text)
            if amounts:
                totals[key] = amounts[-1]
            break
    return totals


def _header(lines, folded) -> tuple[int, dict[str, tuple[float, float]]] | None:
    for i, (line, text) in enumerate(zip(lines, folded)):
        if "miktar" not in text or not any(n in text for n in COLUMNS["name"]):
            continue
        columns = {}
        for chunk in line.chunks:
            label = fold(chunk.text).strip()
            for key, names in COLUMNS.items():
                if key not in columns and label in names:
                    columns[key] = (chunk.x0, chunk.x1)
                    break
        if "name" in columns and "quantity" in columns:
            return i, columns
    return None


def _items(lines, folded) -> list[Item]:
    found = _header(lines, folded)
    if found is None:
        return []
    start, columns = found
    items = []
    for line, text in zip(lines[start + 1 :], folded[start + 1 :]):
        if any(text.lstrip().startswith(lbl) for labels in TOTALS.values() for lbl in labels):
            break
        cells = _assign(line.chunks, columns)
        if "name" not in cells or not ("quantity" in cells or "amount" in cells):
            if items:
                break
            continue
        items.append(_item(cells))
    return items


def _assign(chunks: list[Chunk], columns) -> dict[str, str]:
    cells: dict[str, list[str]] = {}
    for chunk in chunks:
        best = max(columns, key=lambda k: _overlap(chunk, columns[k]))
        if _overlap(chunk, columns[best]) <= 0:
            best = min(columns, key=lambda k: abs(_mid(columns[k]) - (chunk.x0 + chunk.x1) / 2))
        cells.setdefault(best, []).append(chunk.text)
    return {k: " ".join(v) for k, v in cells.items()}


def _overlap(chunk: Chunk, span: tuple[float, float]) -> float:
    return min(chunk.x1, span[1]) - max(chunk.x0, span[0])


def _mid(span: tuple[float, float]) -> float:
    return (span[0] + span[1]) / 2


def _item(cells: dict[str, str]) -> Item:
    item = Item(name=cells["name"].strip())
    if "quantity" in cells:
        item.quantity, unit = _quantity(cells["quantity"])
        item.unit = cells.get("unit", unit) or None
    elif "unit" in cells:
        item.unit = cells["unit"]
    for key in ("unit_price", "vat_amount", "amount"):
        if key in cells:
            setattr(item, key, parse_amount(cells[key]))
    if "vat_rate" in cells:
        m = re.search(r"\d+", cells["vat_rate"])
        item.vat_rate = int(m.group(0)) if m else None
    return item


def _quantity(text: str) -> tuple[Decimal | None, str]:
    m = QUANTITY.match(text.strip())
    if not m:
        return None, text.strip()
    whole, frac, unit = m.groups()
    value = Decimal(whole.replace(".", "") + (f".{frac}" if frac else ""))
    return value, unit.strip()


def _jsonable(value):
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonable(v) for v in value]
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, date):
        return value.isoformat()
    return value
