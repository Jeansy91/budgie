"""Text recognition: reading images, line grouping, and receipts that are photos or scans.

A real recognition takes a second or two, so only a few tests run the engine; the others stub it.
"""

import os
import struct
import subprocess
import sys
import zlib
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import get_settings
from app.main import app
from app.receipts import ocr
from app.receipts.parse import parse

from .pdf_builder import document
from .receipt_image import encode, receipt
from .test_receipts import apply, cats, item, receipts, setup, tx, uploaded

__all__ = ["setup"]  # fixture

ROWS = [
    ("SUPERMARKT MUSTER", ""),
    ("BIO BANANEN", "1,99 B"),
    ("MILCH", "2,18 B"),
    ("COLA ZERO", "1,19 A"),
    ("SHAMPOO", "3,95 A"),
    ("LEERGUT", "-3,25 A"),
    ("SUMME EUR", "6,06"),
    ("12.11.2026", ""),
]
ITEMS = [("BIO BANANEN", "1.99"), ("MILCH", "2.18"), ("COLA ZERO", "1.19"), ("SHAMPOO", "3.95"), ("LEERGUT", "-3.25")]


def parsed_items(text: str) -> list[tuple[str, str]]:
    return [(i.name, str(i.amount)) for i in parse(text, ocr=True).items]


# --- With the engine ------------------------------------------------------


def test_photo_is_read_as_receipt(setup):
    """Tilted and stored sideways, as phones do, with the orientation in EXIF."""
    exif = Image.Exif()
    exif[0x0112] = 6  # to be turned by 90 degrees clockwise
    photo = encode(receipt(ROWS, tilt=3).rotate(90, expand=True), exif=exif)
    r = uploaded(setup, data=photo)
    assert (r["status"], r["read_by"], r["can_read"]) == ("parsed", "ocr", False)
    assert (r["merchant"], r["receipt_date"], r["total"]) == ("SUPERMARKT MUSTER", "2026-11-12", "-6.06")
    assert [(i["name"], i["amount"]) for i in r["items"]] == [(n, str(-Decimal(a))) for n, a in ITEMS]


def test_long_receipt_without_exif_upside_down():
    rows = [(f"ARTIKEL NUMMER {n:02d}", f"{n},{n:02d} B") for n in range(1, 61)]
    text = ocr.read_image(encode(receipt(rows).rotate(180), "PNG"))
    read = {(name.replace(" ", ""), amount) for name, amount in parsed_items(text)}
    expected = {(f"ARTIKELNUMMER{n:02d}", f"{n}.{n:02d}") for n in range(1, 61)}
    assert len(parsed_items(text)) == 60
    # A space lost between words is tolerated, a wrong or missing price is not
    assert len(read & expected) >= 58
    assert {a for _, a in read} == {a for _, a in expected}


def test_blank_photo(setup):
    r = uploaded(setup, data=encode(Image.new("RGB", (600, 800), "white"), "WEBP"))
    assert (r["status"], r["read_by"], r["can_read"], r["items"]) == ("no_text", "ocr", False, [])


def test_scanned_pdf(setup):
    r = uploaded(setup, data=encode(receipt(ROWS), "PDF", resolution=150))
    assert (r["status"], r["read_by"], r["content_type"]) == ("parsed", "ocr", "application/pdf")
    assert [i["name"] for i in r["items"]] == [n for n, _ in ITEMS]


def test_no_network_and_no_telemetry(tmp_path):
    """A fresh process, without the variable set from outside: nothing is sent or written."""
    photo = tmp_path / "photo.jpg"
    photo.write_bytes(encode(receipt(ROWS[:4])))
    home = tmp_path / "home"
    home.mkdir()
    script = """
import sys
def block(event, args):
    if event in ("socket.connect", "socket.getaddrinfo", "socket.gethostbyname", "socket.sendto"):
        raise SystemExit("network access: " + event)
sys.addaudithook(block)
from app.receipts import ocr
print(ocr.read_image(open(sys.argv[1], "rb").read()))
"""
    env = {k: v for k, v in os.environ.items() if k != "ORT_DISABLE_TELEMETRY"}
    result = subprocess.run(  # noqa: S603 - own interpreter and script
        [sys.executable, "-c", script, str(photo)],
        capture_output=True,
        text=True,
        env={**env, "HOME": str(home), "PYTHONDONTWRITEBYTECODE": "1"},
        cwd=Path(__file__).parents[1],
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert "MILCH 2,18" in result.stdout
    # Not compared with "": onnxruntime may warn about the hardware of the machine when it is loaded
    assert "network access" not in result.stderr
    # Telemetry would leave a device ID and a database here
    assert list(home.rglob("*")) == []


# --- Without the engine ---------------------------------------------------


def box(text: str, x: float, y: float, width: float = 100, slope: float = 0, height: float = 20) -> ocr.Box:
    rise = slope * width
    return ocr.Box(((x, y), (x + width, y + rise), (x + width, y + rise + height), (x, y + height)), text)


def test_lines_of_tilted_and_curled_paper():
    # Strongly tilted: the price on the right is lower than the next article on the left
    tilted = [
        box("A", 0, 0, 200, 0.08),
        box("1,00", 600, 48, 80, 0.08),
        box("B", 0, 30, 200, 0.08),
        box("2,00", 600, 78, 80, 0.08),
    ]
    assert ocr.group_lines(tilted) == ["A 1,00", "B 2,00"]
    # Curled: the direction changes from the top to the bottom
    curled = []
    for n in range(12):
        slope = 0.08 - n * 0.015
        y = n * 40
        curled += [box(f"N{n}", 0, y, 200, slope), box(f"P{n}", 500, y + slope * 500, 80, slope)]
    assert ocr.group_lines(curled) == [f"N{n} P{n}" for n in range(12)]
    assert ocr.group_lines([]) == []


def test_tiles_join_without_duplicates(monkeypatch):
    lines = [(f"L{n}", 20 + n * 60) for n in range(100)]  # 6000 px tall

    def recognize(pixels):
        top, height = pixels.start, pixels.shape[0]
        visible = [(t, max(y - top, 0), min(y + 20 - top, height)) for t, y in lines]
        return [box(t, 10, y0, height=y1 - y0) for t, y0, y1 in visible if y1 > y0]

    class Pixels:
        """Stands in for an image: the rows it covers."""

        def __init__(self, start, stop):
            self.start, self.shape = start, (stop - start,)

        def __getitem__(self, key):
            start, stop, _ = key.indices(self.shape[0])
            return Pixels(self.start + start, self.start + stop)

    monkeypatch.setattr(ocr, "_recognize", recognize)
    assert [b.text for b in ocr._detect(Pixels(0, 6000))] == [t for t, _ in lines]


def test_upside_down_coordinates_are_turned():
    boxes = [box("1,00", 100, 0), box("ARTIKEL", 500, 0), box("2,00", 100, 40), box("BROT", 500, 40)]
    boxes += [box("3,00", 100, 80), box("SAFT", 500, 80)]
    lines = ocr.group_lines(boxes)
    assert ocr._upside_down(lines)
    assert ocr.group_lines(ocr._turn_over(boxes, 700, 100)) == ["SAFT 3,00", "BROT 2,00", "ARTIKEL 1,00"]
    assert not ocr._upside_down(["BROT 2,00", "1,99 x 2", "SUMME 3,99"])


def test_text_running_sideways():
    assert ocr._sideways([box("ARTIKEL", 0, 0, 20, height=200)])
    assert not ocr._sideways([box("ARTIKEL", 0, 0, 200, height=20)])
    assert not ocr._sideways([])


@pytest.mark.parametrize(
    ("line", "amount"),
    [
        ("Brot 1, 99", "1.99"),
        ("Brot 12 ,99 B", "12.99"),
        ("Brot 1O,5O B", "10.50"),
        ("Brot l,I9", "1.19"),
        ("Brot -0, 25", "-0.25"),
        ("Brot 3,95 A*", "3.95"),
        ("Brot 4,29B", "4.29"),
    ],
)
def test_repair_of_recognition_mistakes(line, amount):
    assert parsed_items(line) == [("Brot", amount)]


def test_repair_only_for_recognized_text():
    assert parse("Brot 1O,5O").items == []
    assert parse("Brot 1, 99").items == []
    # Words stay words, and a date followed by the time is split
    assert parsed_items("Ol,OI 1,00") == [("Ol,OI", "1.00")]
    assert parse("20.12.202618:23", ocr=True).date == date(2026, 12, 20)


def png_header(width: int, height: int) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(b"\0")) + chunk(b"IEND", b"")


@pytest.mark.filterwarnings("ignore::PIL.Image.DecompressionBombWarning")
@pytest.mark.parametrize("size", [(11_000, 10_000), (60_000, 60_000)])
def test_huge_images_are_not_decoded(monkeypatch, size):
    monkeypatch.setattr(ocr, "_image_lines", lambda image: pytest.fail("decoded"))
    with pytest.raises(ocr.OcrError):
        ocr.read_image(png_header(*size))


def test_huge_images_in_pdfs_are_not_rendered(monkeypatch):
    monkeypatch.setattr(ocr, "_image_lines", lambda image: pytest.fail("rendered"))
    monkeypatch.setattr(ocr, "MAX_PIXELS", 1000)
    with pytest.raises(ocr.OcrError):
        ocr.read_pdf(encode(Image.new("RGB", (100, 100), "white"), "PDF"))


def test_scan_page_limit_and_transparency(monkeypatch):
    seen = []
    monkeypatch.setattr(ocr, "_image_lines", lambda image: seen.append(image) or ["x"])
    assert ocr.read_pdf(document(*[b""] * 9)) == "\n".join("x" * ocr.MAX_PDF_PAGES)
    ocr.read_image(encode(Image.new("RGBA", (50, 50), (0, 0, 0, 0)), "PNG"))
    assert seen[-1].getpixel((0, 0)) == (255, 255, 255)


# --- API ------------------------------------------------------------------

TEXT = "Markt\nBrot 5,85\nSUMME 5,85"


@pytest.fixture
def engine(monkeypatch):
    """Replaces the recognition; set `engine.text` to an exception to let it fail."""

    class Engine:
        text: str | Exception = TEXT
        calls = 0

        def read(self, data):
            self.calls += 1
            if isinstance(self.text, Exception):
                raise self.text
            return self.text

    fake = Engine()
    monkeypatch.setattr(ocr, "read_image", fake.read)
    monkeypatch.setattr(ocr, "read_pdf", fake.read)
    return fake


PHOTO = b"\xff\xd8\xff"


def read(client, receipt_id: int, **kwargs):
    return client.post(f"/api/receipts/{receipt_id}/read", **kwargs)


def test_engine_failure_keeps_the_upload(setup, engine, caplog):
    engine.text = ocr.OcrError("MemoryError")
    r = uploaded(setup, data=PHOTO)
    assert (r["status"], r["read_by"], r["can_read"]) == ("image", None, True)
    assert "Text recognition failed: MemoryError" in caplog.text
    scan = uploaded(setup, data=document(b""))
    assert (scan["status"], scan["read_by"], scan["can_read"]) == ("no_text", None, True)
    assert setup.get(f"/api/receipts/{r['id']}/file").content == PHOTO

    failed = read(setup, r["id"])
    assert failed.status_code == 503
    assert "später" in failed.json()["detail"]
    assert receipts(setup, "Markt")[0] == r


def test_disabled(setup, engine, monkeypatch):
    monkeypatch.setattr(get_settings(), "ocr_enabled", False)
    r = uploaded(setup, data=PHOTO)
    scan = uploaded(setup, data=document(b""))
    assert [(x["status"], x["read_by"], x["can_read"]) for x in (r, scan)] == [
        ("image", None, False),
        ("no_text", None, False),
    ]
    assert read(setup, r["id"]).status_code == 409
    assert engine.calls == 0
    monkeypatch.setattr(get_settings(), "ocr_enabled", True)
    assert receipts(setup, "Markt")[0]["can_read"] is True


def test_read_later(setup, engine, monkeypatch):
    monkeypatch.setattr(get_settings(), "ocr_enabled", False)
    photo = uploaded(setup, data=PHOTO)
    scan = uploaded(setup, "Markt zwei", document(b""))
    monkeypatch.setattr(get_settings(), "ocr_enabled", True)

    r = read(setup, photo["id"])
    assert r.status_code == 200, r.text
    r = r.json()
    assert (r["status"], r["read_by"], r["can_read"], r["total"]) == ("parsed", "ocr", False, "-5.85")
    assert [(i["name"], i["amount"]) for i in r["items"]] == [("Brot", "-5.85")]
    assert receipts(setup, "Markt") == [r]
    again = read(setup, r["id"], headers={"Accept-Language": "en"})
    assert (again.status_code, again.json()["detail"]) == (409, "This receipt cannot be read (again)")

    engine.text = " \n"
    r = read(setup, scan["id"]).json()
    assert (r["status"], r["read_by"], r["can_read"], r["items"]) == ("no_text", "ocr", False, [])
    assert engine.calls == 2


def test_applied_or_text_receipts_are_not_read(setup, engine):
    engine.text = ocr.OcrError("x")
    photo = uploaded(setup, data=PHOTO)
    assert apply(setup, photo, item("A", "-5.85", cats(setup)[0])).status_code == 200
    assert receipts(setup, "Markt")[0]["can_read"] is False
    assert read(setup, photo["id"]).status_code == 409
    pdf = uploaded(setup, "Markt zwei")
    assert (pdf["read_by"], pdf["can_read"]) == ("text", False)
    assert read(setup, pdf["id"]).status_code == 409


def test_read_needs_access(setup, engine):
    engine.text = ocr.OcrError("x")
    r = uploaded(setup, data=PHOTO)
    setup.post("/api/users", json={"username": "kim", "display_name": "Kim", "password": "geheim123"})
    kim = TestClient(app)
    kim.post("/api/auth/login", json={"username": "kim", "password": "geheim123"})
    admin_id = setup.get("/api/auth/me").json()["id"]
    setup.patch(f"/api/accounts/{tx(setup, 'Markt')['account_id']}", json={"shared": False, "member_ids": [admin_id]})
    assert read(kim, r["id"]).status_code == 404
    assert engine.calls == 1
