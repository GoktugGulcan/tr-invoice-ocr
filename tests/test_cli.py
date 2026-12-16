import csv
import json

from trdoc.cli import main


def test_extract_summary(examples, capsys):
    assert main(["extract", str(examples / "e-fatura.pdf")]) == 0
    out = capsys.readouterr().out
    assert "DHT2026000000147" in out
    assert "19.642,80 TL" in out
    assert "checks   ok" in out


def test_extract_json(examples, capsys):
    main(["extract", str(examples / "e-irsaliye.pdf"), "--json"])
    data = json.loads(capsys.readouterr().out)
    assert data["kind"] == "despatch"
    assert data["items"][0]["quantity"] == "1000"


def test_extract_csv(examples, tmp_path, capsys):
    docs, items = tmp_path / "docs.csv", tmp_path / "items.csv"
    pdfs = [str(examples / "e-fatura.pdf"), str(examples / "e-irsaliye.pdf")]
    assert main(["extract", *pdfs, "--csv", str(docs), "--items-csv", str(items)]) == 0
    rows = list(csv.DictReader(docs.open(encoding="utf-8-sig")))
    assert [r["number"] for r in rows] == ["DHT2026000000147", "KBL2026000000088"]
    assert len(list(csv.DictReader(items.open(encoding="utf-8-sig")))) == 8


def test_missing_file(tmp_path, capsys):
    assert main(["extract", str(tmp_path / "nope.pdf")]) == 2


def test_empty_folder(tmp_path, capsys):
    assert main(["extract", str(tmp_path)]) == 2


def test_vkn(capsys):
    assert main(["vkn", "4540536920"]) == 0
    assert main(["vkn", "4540536920", "4540536921"]) == 1
    assert "invalid" in capsys.readouterr().out
