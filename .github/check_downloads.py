"""Check the public files linked from SERVICES.md. No login or EXE execution."""

import csv
import hashlib
import json
import re
import time
import xml.etree.ElementTree as ET
from http.client import IncompleteRead
from io import BytesIO, StringIO
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zipfile import ZipFile

from openpyxl import load_workbook
from PIL import Image

PAGE = (Path(__file__).resolve().parents[1] / "SERVICES.md").read_text(encoding="utf-8")
BASE = "https://github.com/FDGOD1337/"


def fetch(url, *, digest_only=False, mirrors=()):
    # Only retry transient transport errors. Missing or private files fail immediately.
    targets = (url, *mirrors)
    for attempt in range(5):
        target = targets[attempt % len(targets)]
        request = Request(target, headers={"User-Agent": "portfolio-download-check"})
        if target.startswith("https://api.github.com/"):
            request.add_header("Accept", "application/vnd.github.raw+json")
        try:
            with urlopen(request, timeout=40) as stream:
                if digest_only:
                    return hashlib.file_digest(stream, "sha256").hexdigest()
                return stream.read()
        except (URLError, TimeoutError, IncompleteRead, ConnectionError) as exc:
            if (
                isinstance(exc, HTTPError)
                and 400 <= exc.code < 500
                and exc.code not in (408, 429)
            ):
                raise
            if attempt == 4:
                raise
            print(f"{url} | {exc} | retry {attempt + 1}")
            time.sleep(2**attempt)


def example(repo, path):
    assert any(
        f"({BASE}{repo}/{view}/main/{path})" in PAGE for view in ("raw", "blob")
    ), path
    mirrors = (
        f"https://raw.githubusercontent.com/FDGOD1337/{repo}/refs/heads/main/{path}",
        f"https://api.github.com/repos/FDGOD1337/{repo}/contents/{path}?ref=main",
    )
    return BytesIO(fetch(f"{BASE}{repo}/raw/main/{path}", mirrors=mirrors))


def check_prices():
    before = load_workbook(example("excelmaster", "demo/catalog.xlsx"))["Товары"]
    after = load_workbook(example("excelmaster", "demo/report.xlsx"))
    source = example("excelmaster", "demo/supplier.csv").read().decode("utf-8-sig")
    supplier = list(csv.DictReader(StringIO(source), delimiter=";"))
    assert len(supplier) == 8
    assert [r["Price"] for r in supplier if r["SKU"] == "HD-10"] == ["590", "690"]
    expected = list(before.values)[1:]
    assert len(expected) == 6
    prices = {"0017": 2750, "AU-02": 790}
    assert [(r[0], r[2]) for r in expected[:2]] == [("0017", 2500), ("AU-02", 990)]
    assert list(after["Каталог"].values)[1:] == [
        (sku, name, prices.get(sku, price), stock, warehouse)
        for sku, name, price, stock, warehouse in expected
    ]
    assert len(list(after["На проверку"].values)[1:]) == 6
    print("ExcelMaster | 6 products, 2 prices updated, 6 rows for review")


def word_text(name):
    with ZipFile(example("docflow", f"examples/{name}.docx")) as doc:
        xml = ET.fromstring(doc.read("word/document.xml"))
        return "".join(xml.itertext())


def check_documents():
    source = example("docflow", "examples/data.csv").read().decode("utf-8-sig")
    rows = list(csv.DictReader(StringIO(source)))
    assert len(rows) == 3 and rows[0]["amount"] == "2600"
    expected = word_text("template")
    assert "{{amount}}" in expected
    for key, value in rows[0].items():
        expected = expected.replace("{{" + key + "}}", value)
    assert expected == word_text("DEMO-001") and "{{" not in expected
    print("DocFlow | every field in DEMO-001 matches the first CSV row")


def check_examples():
    check_prices()
    check_documents()
    book = load_workbook(
        example("tutorcrm", "docs/TutorCRM-example.xlsx"), data_only=True
    )
    rows = list(book["По ученикам"].values)
    assert rows[-1][0] == "Итого" and rows[-1][3:6] == (4000, 3000, 1000)
    assert rows[-1][9] == 10000 and sum(r[5] for r in rows[3:-1]) == 1000
    print("TutorCRM | 4000 earned, 3000 received, 1000 due, 10000 forecast")
    log = example("filepilot", "demo/rename_log.csv").read().decode("utf-8-sig")
    assert list(csv.reader(StringIO(log))) == [["old", "new"]] + [
        [f"camera-{i:02}.png", f"product_{100 + i:04}.png"] for i in range(1, 13)
    ]
    print("FilePilot | all 12 source and destination names match")
    with Image.open(example("photobatch", "preview.png")) as image:
        assert image.format == "PNG" and image.size == (320, 360)
        image.load()
    print("PhotoBatch | decoded 320x360 PNG preview")


def check_release(repo, app):
    if app == "StockHold":
        tag = re.search(r"/releases/download/(stockhold-v[\d.]+)/StockHold\.exe", PAGE)
        assert tag, "StockHold release link missing"
        root = f"{BASE}{repo}/releases/download/{tag[1]}/"
    else:
        root = f"{BASE}{repo}/releases/latest/download/"
    filename = app + ".exe"
    assert f"({root}{filename})" in PAGE, filename
    manifest = fetch(root + "SHA256SUMS.txt").decode("utf-8-sig")
    hashes = {
        name: value
        for value, name in (
            line.split() for line in manifest.splitlines() if line.strip()
        )
    }
    assert fetch(root + filename, digest_only=True) == hashes[filename], filename
    print(f"{filename} | SHA-256 OK")
    if app != "StockHold":
        return
    for name in ("StockHold-server.zip", "openapi.json", "pool-comparison.txt"):
        data = fetch(root + name)
        assert hashlib.sha256(data).hexdigest() == hashes[name], name
        if name.endswith(".zip"):
            with ZipFile(BytesIO(data)) as archive:
                assert archive.testzip() is None
                assert archive.read("StockHold/VERSION").decode().strip() == tag[
                    1
                ].removeprefix("stockhold-v")
                assert archive.read("StockHold/start.py") and archive.read(
                    "StockHold/compose.yaml"
                )
        elif name.endswith(".json"):
            assert json.loads(data)["info"]["version"] == tag[1].removeprefix(
                "stockhold-v"
            )
        print(f"{name} | SHA-256 OK")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled.")
    check_examples()
    check_release("FDGOD1337", "StockHold")
    for name in ("ExcelMaster", "DocFlow", "PhotoBatch", "FilePilot", "TutorCRM"):
        check_release(name.lower(), name)
