from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from . import __version__, parse
from .extract import Document
from .ids import is_tckn, is_vkn
from .reader import IMAGE_SUFFIXES

SUFFIXES = IMAGE_SUFFIXES | {".pdf"}
KINDS = {"invoice": "e-Fatura", "despatch": "e-İrsaliye", None: "unknown"}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="trdoc", description="Read Turkish e-Fatura / e-İrsaliye documents")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = ap.add_subparsers(dest="command", required=True)

    ex = sub.add_parser("extract", help="extract fields from PDFs or scans")
    ex.add_argument("paths", nargs="+", type=Path, help="files or folders")
    ex.add_argument("--engine", choices=["auto", "text", "ocr"], default="auto")
    ex.add_argument("--json", action="store_true", help="print JSON instead of a summary")
    ex.add_argument("--csv", type=Path, help="write one row per document to this CSV")
    ex.add_argument("--items-csv", type=Path, help="write one row per line item to this CSV")
    ex.add_argument("--strict", action="store_true", help="exit 1 if any document has warnings")

    vk = sub.add_parser("vkn", help="check VKN / TCKN numbers")
    vk.add_argument("numbers", nargs="+")

    args = ap.parse_args(argv)
    _utf8_when_redirected()
    if args.command == "vkn":
        return _vkn(args.numbers)
    return _extract(args)


def _utf8_when_redirected() -> None:
    # on Windows a pipe or file gets the legacy code page, which has no Ş or İ
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and not stream.isatty():
            stream.reconfigure(encoding="utf-8")


def _vkn(numbers: list[str]) -> int:
    bad = 0
    for n in numbers:
        kind = "VKN" if is_vkn(n) else "TCKN" if is_tckn(n) else None
        print(f"{n}  {kind + ' ok' if kind else 'invalid'}")
        bad += kind is None
    return 1 if bad else 0


def _extract(args) -> int:
    files = _collect(args.paths)
    if not files:
        print("no PDF or image files found", file=sys.stderr)
        return 2

    results: list[tuple[Path, Document]] = []
    for path in files:
        try:
            results.append((path, parse(path, engine=args.engine)))
        except Exception as exc:  # one bad file should not stop a batch
            print(f"{path}: {exc}", file=sys.stderr)

    if args.json:
        payload = [{"file": str(p), **d.to_dict()} for p, d in results]
        print(json.dumps(payload[0] if len(payload) == 1 else payload, ensure_ascii=False, indent=2))
    else:
        for path, doc in results:
            print(summary(path, doc))
    if args.csv:
        write_csv(args.csv, results)
    if args.items_csv:
        write_items_csv(args.items_csv, results)

    if len(results) < len(files):
        return 2
    return 1 if args.strict and any(d.warnings for _, d in results) else 0


def _collect(paths: list[Path]) -> list[Path]:
    files = []
    for p in paths:
        if p.is_dir():
            files += sorted(f for f in p.rglob("*") if f.suffix.lower() in SUFFIXES)
        else:
            files.append(p)
    return files


def summary(path: Path, doc: Document) -> str:
    t = doc.totals
    out = [
        f"{path.name}  [{KINDS.get(doc.kind, doc.kind)}, {doc.source}]",
        f"  number   {doc.number or '-'}",
        f"  date     {doc.date.strftime('%d.%m.%Y') if doc.date else '-'}",
        f"  seller   {doc.seller.name or '-'}  ({doc.seller.tax_id or '-'})",
        f"  buyer    {doc.buyer.name or '-'}  ({doc.buyer.tax_id or '-'})",
    ]
    if doc.items:
        out.append(f"  items    {len(doc.items)}")
        for item in doc.items:
            qty = f"{item.quantity:g} {item.unit or ''}".strip() if item.quantity is not None else ""
            amount = _money(item.amount) if item.amount is not None else ""
            out.append(f"    - {item.name[:38]:<38} {qty:>12} {amount:>14}")
    for key in ("net", "vat", "payable"):
        if key in t:
            out.append(f"  {key:<8} {_money(t[key])}")
    out += [f"  ! {w}" for w in doc.warnings] or ["  checks   ok"]
    return "\n".join(out)


def _money(value) -> str:
    return f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " TL"


def write_csv(target: Path, results) -> None:
    fields = ["file", "kind", "number", "date", "ettn", "seller", "seller_tax_id",
              "buyer", "buyer_tax_id", "net", "vat", "gross", "payable", "items", "warnings"]  # fmt: skip
    with target.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for path, doc in results:
            d = doc.to_dict()
            w.writerow({
                "file": path.name, "kind": d["kind"], "number": d["number"], "date": d["date"],
                "ettn": d["ettn"], "seller": d["seller"]["name"], "seller_tax_id": d["seller"]["tax_id"],
                "buyer": d["buyer"]["name"], "buyer_tax_id": d["buyer"]["tax_id"],
                **{k: d["totals"].get(k) for k in ("net", "vat", "gross", "payable")},
                "items": len(d["items"]), "warnings": "; ".join(d["warnings"]),
            })  # fmt: skip


def write_items_csv(target: Path, results) -> None:
    fields = ["file", "number", "line", "name", "quantity", "unit",
              "unit_price", "vat_rate", "vat_amount", "amount"]  # fmt: skip
    with target.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for path, doc in results:
            for i, item in enumerate(doc.to_dict()["items"], 1):
                w.writerow({"file": path.name, "number": doc.number, "line": i, **item})


if __name__ == "__main__":
    sys.exit(main())
