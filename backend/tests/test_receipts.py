"""Receipts: parser, upload, proposals, applying items and serving files."""

import zlib
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from io import BytesIO
from urllib.parse import unquote

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader, PdfWriter
from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.main import app
from app.models import Household, Receipt, ReceiptItem, User, UserSession
from app.receipts import detect, pdf, service
from app.receipts.parse import parse
from app.security import hash_token

from .conftest import find_category
from .pdf_builder import assemble, columns_pdf, document, page, text_pdf
from .test_transfers import IBAN_FOREIGN, make_accounts, parsed, store

REWE = [
    "REWE Markt GmbH",
    "Musterstr. 1",
    "50667 Köln",
    "UID Nr.: DE812706034",
    "                EUR",
    "BIO BANANEN               1,99 B",
    "0,532 kg x     1,99 EUR/kg",
    "MILCH                     2,18 B *",
    "   2 Stk x    1,09",
    "MÜSLI                     3,49 B",
    "COLA ZERO                 1,19 A",
    "PFAND                     0,25 A",
    "LEERGUT                  -3,25 A",
    "--------------------------------------",
    "SUMME          EUR        5,85",
    "======================================",
    "Geg. Mastercard   EUR     5,85",
    "Steuer %     Netto     Steuer    Brutto",
    "A= 19,0%     -1,52     -0,29     -1,81",
    "B=  7,0%      7,16      0,50      7,66",
    "Gesamtbetrag  5,64      0,21      5,85",
    "12.11.2026   18:23   Bon-Nr.:1234",
    "Mit diesem Einkauf hast du 0,05 EUR PAYBACK Punkte gesammelt",
]
REWE_ITEMS = [
    ("BIO BANANEN", "1.99", "0.532"),
    ("MILCH", "2.18", "2"),
    ("MÜSLI", "3.49", None),
    ("COLA ZERO", "1.19", None),
    ("PFAND", "0.25", None),
    ("LEERGUT", "-3.25", None),
]


def items_of(text: list[str]) -> list[tuple[str, str, str | None]]:
    result = parse("\n".join(text))
    return [(i.name, str(i.amount), None if i.quantity is None else str(i.quantity)) for i in result.items]


# --- Parser ---------------------------------------------------------------


def test_parse_rewe_ebon():
    result = parse("\n".join(REWE))
    assert result.merchant == "REWE Markt GmbH"
    assert result.date == date(2026, 11, 12)
    assert result.total == Decimal("5.85")
    assert items_of(REWE) == REWE_ITEMS
    assert sum(i.amount for i in result.items) == result.total


def test_parse_several_items_on_a_line():
    assert items_of(["BIO BANANEN 1,99 B MILCH 1,09 B * EIER 2,49B"]) == [
        ("BIO BANANEN", "1.99", None),
        ("MILCH", "1.09", None),
        ("EIER", "2.49", None),
    ]


def test_parse_german_invoice():
    text = [
        "Muster Versand GmbH",
        "Rechnung Nr. 4711",
        "Lieferdatum: 01.10.2026",
        "Rechnungsdatum: 03.10.2026",
        "Pos Artikel Menge Einzelpreis Gesamt",
        "1 Schreibtisch 1 1.199,00 € 1.199,00 €",
        "2 Kabel 2m 3 4,00 EUR 12,00 EUR",
        "Zwischensumme 1.211,00 €",
        "Rabatt 11,00- €",
        "Versandkosten 4,90 €",
        "Summe netto 1.012,52 €",
        "zzgl. 19% MwSt 192,38 €",
        "Gesamtbetrag: 1.204,90 €",
        "Zahlung per Vorkasse 1.204,90 €",
    ]
    result = parse("\n".join(text))
    assert (result.merchant, result.date, result.total) == (
        "Muster Versand GmbH",
        date(2026, 10, 3),
        Decimal("1204.90"),
    )
    assert items_of(text) == [
        ("Schreibtisch", "1199.00", "1"),
        ("Kabel 2m", "12.00", "3"),
        ("Rabatt", "-11.00", None),
        ("Versandkosten", "4.90", None),
    ]


def test_parse_english_receipt():
    text = [
        "Corner Shop",
        "Date: 2026-03-09",
        "2 x Coffee €5.00",
        "Widget 1,234.56",
        "Deposit return -0.25",
        "Subtotal 1,239.31",
        "VAT 20% 206.55",
        "Total 1,239.31",
        "Cash 1,300.00",
        "Change 60.69",
        "You saved 2.00",
    ]
    result = parse("\n".join(text))
    assert (result.merchant, result.date, result.total) == ("Corner Shop", date(2026, 3, 9), Decimal("1239.31"))
    assert items_of(text) == [
        ("Coffee", "5.00", "2"),
        ("Widget", "1234.56", None),
        ("Deposit return", "-0.25", None),
    ]


def test_parse_edge_cases():
    empty = parse("")
    assert (empty.merchant, empty.date, empty.total, empty.items) == (None, None, None, [])
    # Item names that look like payment words, impossible dates, amounts without a name
    result = parse("31.02.2026\nMüsli Bar 1,00\nGeschenkkarte 25,00 EUR\n12,00\n99999999999,00\nVersion 1.0")
    assert result.date is None
    assert [i.name for i in result.items] == ["Müsli Bar", "Geschenkkarte"]
    assert result.total is None
    assert items_of(["Pfand - 0,25", "Bon 0,25 -"])[0][1] == "-0.25"


def test_parser_limits():
    assert len(parse("\n".join(f"Artikel {i} 1,00" for i in range(500))).items) == 300
    assert len(parse("x" * 400 + " 1,00").items[0].name) == 255
    # Hostile input: long runs that would make a backtracking pattern explode
    hostile = ["1" * 400 + "x", "1.111" * 90, "Summe " + "1," * 200, "1 " * 240 + "x", "2 x " * 100]
    parse("\n".join(hostile * 500))


@pytest.mark.parametrize(
    ("line", "name", "quantity"),
    [
        ("H-MILCH 3,5% 2,38 B", "H-MILCH 3,5%", None),
        ("Milch 1,5 % 0,99", "Milch 1,5 %", None),
        ("PFAND 1,50 EUR 1,50 A", "PFAND", None),
        ("Widget 2 19% 9,99 19,98", "Widget", "2"),
        ("Widget 2 9,99 19% 19,98", "Widget", "2"),
    ],
)
def test_parse_percent_in_names_and_columns(line, name, quantity):
    [(found, _, found_quantity)] = items_of([line])
    assert (found, found_quantity) == (name, quantity)


def test_parser_ignores_superscript_digits():
    assert items_of(["Fliesen m² ² 9,99 19,98"])[0][1] == "19.98"


def test_detect_file_types():
    assert detect.detect(b"%PDF-1.7") == "application/pdf"
    assert detect.detect(b"\xff\xd8\xff\xe0") == "image/jpeg"
    assert detect.detect(b"\x89PNG\r\n\x1a\n") == "image/png"
    assert detect.detect(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "image/webp"
    assert detect.detect(b"<html>") is None
    assert detect.detect(b"") is None


def test_extract_columns_layout():
    data = columns_pdf([("BIO BANANEN", "1,99 B"), ("MÜSLI", "3,49 B"), ("SUMME", "EUR 5,48")])
    assert [" ".join(line.split()) for line in pdf.extract_text(data).splitlines()] == [
        "BIO BANANEN 1,99 B",
        "MÜSLI 3,49 B",
        "SUMME EUR 5,48",
    ]


def test_extract_limits(monkeypatch):
    pages = [page([f"Seite {i} 1,00"]) for i in range(25)]
    text = pdf.extract_text(document(*pages))
    assert "Seite 19 " in " ".join(text.split()) + " "
    assert "Seite 20" not in " ".join(text.split())
    monkeypatch.setattr(pdf, "MAX_TEXT_LENGTH", 10)
    assert len(pdf.extract_text(document(*pages)).replace("\n", "")) <= 10
    monkeypatch.setattr(pdf, "MAX_CONTENT_BYTES", 10)
    with pytest.raises(pdf.UnreadablePdf):
        pdf.extract_text(text_pdf(["x"]))


def test_safe_filename():
    pdf_type = "application/pdf"
    assert service.safe_filename("../../etc/passwd", pdf_type) == "passwd"
    assert service.safe_filename("C:\\temp\\bon.pdf", pdf_type) == "bon.pdf"
    assert service.safe_filename('a"\r\nSet-Cookie: x\x00\u202e.pdf', pdf_type) == 'a"Set-Cookie: x.pdf'
    assert service.safe_filename("..", pdf_type) == "receipt.pdf"
    assert service.safe_filename(None, "image/jpeg") == "receipt.jpg"
    long = service.safe_filename("a" * 400 + ".pdf", pdf_type)
    assert len(long) == 255 and long.endswith(".pdf")
    assert len(service.safe_filename("a" * 400, pdf_type)) == 255


# --- API ------------------------------------------------------------------


@pytest.fixture
def setup(admin, no_ai):
    a, _ = make_accounts(admin)
    store(
        a,
        parsed("Markt", "-5.85", IBAN_FOREIGN),
        parsed("Markt zwei", "-5.85", IBAN_FOREIGN, day=6),
        parsed("Erstattung", "5.85", IBAN_FOREIGN),
    )
    return admin


def tx(client, payee: str) -> dict:
    return next(t for t in client.get("/api/transactions").json()["items"] if t["payee"] == payee)


def payees(client, **params) -> set[str]:
    return {t["payee"] for t in client.get("/api/transactions", params=params).json()["items"]}


def upload(client, payee: str, data: bytes, name: str = "bon.pdf", mime: str = "application/pdf", **kwargs):
    return client.post(
        f"/api/transactions/{tx(client, payee)['id']}/receipts", files={"file": (name, data, mime)}, **kwargs
    )


def uploaded(client, payee: str = "Markt", data: bytes | None = None) -> dict:
    r = upload(client, payee, text_pdf(REWE) if data is None else data)
    assert r.status_code == 201, r.text
    return r.json()


def receipts(client, payee: str) -> list[dict]:
    return client.get(f"/api/transactions/{tx(client, payee)['id']}/receipts").json()


def item(name: str, amount: str, category_id: int | None, quantity: str | None = None) -> dict:
    return {"name": name, "quantity": quantity, "amount": amount, "category_id": category_id}


def apply(client, receipt: dict, *items: dict):
    return client.put(f"/api/receipts/{receipt['id']}/items", json={"items": list(items)})


def cats(client) -> tuple[int, int, int]:
    return (
        find_category(client, "Lebensmittel", "Supermarkt"),
        find_category(client, "Lebensmittel", "Getränke"),
        find_category(client, "Shopping", "Kleidung"),
    )


def test_upload_pdf(setup):
    r = uploaded(setup)
    assert r["status"] == "parsed"
    assert r["content_type"] == "application/pdf"
    assert r["filename"] == "bon.pdf"
    assert r["size"] == len(text_pdf(REWE))
    assert (r["merchant"], r["receipt_date"], r["total"], r["applied"]) == (
        "REWE Markt GmbH",
        "2026-11-12",
        "-5.85",
        False,
    )
    assert [(i["name"], i["amount"], i["quantity"]) for i in r["items"]] == [
        (name, str(-Decimal(amount)), quantity) for name, amount, quantity in REWE_ITEMS
    ]
    assert {(i["category_id"], i["category_source"]) for i in r["items"]} == {(None, None)}
    assert receipts(setup, "Markt") == [r]
    assert tx(setup, "Markt")["receipt_count"] == 1
    assert setup.get(f"/api/transactions/{r['transaction_id']}").json()["receipt_count"] == 1
    assert tx(setup, "Markt zwei")["receipt_count"] == 0


def test_upload_on_income_keeps_printed_sign(setup):
    r = uploaded(setup, "Erstattung")
    assert r["total"] == "5.85"
    assert r["items"][0]["amount"] == "1.99"
    # A return slip with a negative total on a refund still matches the transaction's sign
    r = uploaded(setup, "Erstattung", text_pdf(["Markt", "LEERGUT -5,85 A", "SUMME -5,85"]))
    assert (r["total"], r["items"][0]["amount"]) == ("5.85", "5.85")


def test_upload_columns_ebon(setup):
    r = uploaded(setup, data=columns_pdf([("BIO BANANEN", "1,99 B"), ("MÜSLI", "3,86 B"), ("SUMME", "EUR 5,85")]))
    assert [(i["name"], i["amount"]) for i in r["items"]] == [("BIO BANANEN", "-1.99"), ("MÜSLI", "-3.86")]


def encrypted(user_password: str) -> bytes:
    writer = PdfWriter()
    writer.append(PdfReader(BytesIO(text_pdf(REWE))))
    writer.encrypt(user_password=user_password, owner_password="owner", algorithm="AES-256")
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (b"%PDF-1.4\ngarbage", "unreadable"),
        (text_pdf(REWE)[:200], "unreadable"),
        (encrypted("secret"), "unreadable"),
        (encrypted(""), "parsed"),
        (document(b""), "no_text"),
        (text_pdf(["Hallo"]), "parsed"),
    ],
    ids=["garbage", "truncated", "password", "empty-password", "scan", "no-items"],
)
def test_pdf_status(setup, data, expected):
    r = uploaded(setup, data=data)
    assert r["status"] == expected
    # The blank scan goes through text recognition, which finds nothing
    assert r["read_by"] == {"parsed": "text", "no_text": "ocr", "unreadable": None}[expected]
    # Only the readable receipt has items
    assert len(r["items"]) == (len(REWE_ITEMS) if r["total"] else 0)


def test_upload_image_type_from_content(setup):
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 10
    r = upload(setup, "Markt", png, name="foto.pdf", mime="application/pdf")
    assert r.status_code == 201
    assert (r.json()["content_type"], r.json()["status"], r.json()["items"]) == ("image/png", "image", [])


def test_upload_rejected(setup, monkeypatch):
    r = upload(setup, "Markt", b"<svg/>", name="x.png", mime="image/png")
    assert r.status_code == 415
    assert r.json()["detail"] == "Nur PDF, JPEG, PNG und WebP werden unterstützt"
    monkeypatch.setattr(get_settings(), "max_receipt_bytes", 1024 * 1024)
    r = upload(setup, "Markt", b"%PDF-" + b"0" * 1024 * 1024, headers={"Accept-Language": "en"})
    assert r.status_code == 413
    assert r.json()["detail"] == "The file is too large (at most 1 MB)"
    assert receipts(setup, "Markt") == []


def test_receipt_limit(setup):
    for _ in range(service.MAX_RECEIPTS):
        uploaded(setup, data=b"\xff\xd8\xff")
    r = upload(setup, "Markt", b"\xff\xd8\xff")
    assert r.status_code == 400
    assert tx(setup, "Markt")["receipt_count"] == 20


def test_apply_creates_shares_and_learns(setup):
    market, drinks, clothes = cats(setup)
    r = uploaded(setup)
    out = apply(
        setup,
        r,
        item("Bananen", "-1.99", market, "0.532"),
        item("Cola  Zero", "-1.19", drinks),
        item("Socken", "-2.67", clothes),
        item("Wasser", "-0.25", drinks),
        item("Leergut", "3.25", drinks),
        item("Müsli", "-3.00", market),
    )
    assert out.status_code == 200, out.text
    receipt, transaction = out.json()["receipt"], out.json()["transaction"]
    assert receipt["applied"] is True
    assert {i["category_source"] for i in receipt["items"]} == {"manual"}
    assert receipt["items"][1]["name"] == "Cola Zero"
    assert transaction["category_source"] == "split"
    assert transaction["receipt_count"] == 1
    assert [(s["category_id"], s["amount"]) for s in transaction["splits"]] == [
        (market, "-4.99"),
        (drinks, "1.81"),
        (clothes, "-2.67"),
    ]
    assert transaction["splits"][0]["description"] == "Bananen, Müsli"
    assert transaction["category_id"] == market
    assert receipts(setup, "Markt")[0]["items"][0]["quantity"] == "0.532"
    assert payees(setup, q="leergut") == {"Markt"}

    # The same article is proposed with the category chosen before, others with nothing
    other = uploaded(setup, "Markt zwei", text_pdf(["Markt", "COLA ZERO 1,19 A", "Neues 4,66", "SUMME 5,85"]))
    assert [(i["category_id"], i["category_source"]) for i in other["items"]] == [(drinks, "learned"), (None, None)]
    # ...and with the transaction's category when it has one
    setup.patch(f"/api/transactions/{other['transaction_id']}", json={"category_id": clothes})
    assert [(i["category_id"], i["category_source"]) for i in receipts(setup, "Markt zwei")[0]["items"]] == [
        (drinks, "learned"),
        (clothes, "transaction"),
    ]

    # The most recent decision wins
    apply(setup, r, item("cola zero", "-5.00", clothes), item("x", "-0.85", market))
    assert receipts(setup, "Markt zwei")[0]["items"][0]["category_id"] == clothes


def test_apply_single_category(setup):
    market, drinks, _ = cats(setup)
    r = uploaded(setup)
    out = apply(setup, r, item("A", "-5.00", market), item("B", "-0.85", market)).json()["transaction"]
    assert (out["splits"], out["category_id"], out["category_source"]) == ([], market, "manual")
    # A category adding up to zero is dropped
    out = apply(
        setup, r, item("A", "-5.85", market), item("Pfand", "-0.25", drinks), item("Leergut", "0.25", drinks)
    ).json()["transaction"]
    assert (out["splits"], out["category_id"], out["category_source"]) == ([], market, "manual")


@pytest.mark.parametrize(
    ("items", "status", "message"),
    [
        ([], 400, "keine Positionen"),
        ([("A", "-5.00", "m")], 400, "genau"),
        ([("A", "-5.85", None)], 400, "Kategorie"),
        ([("   ", "-5.85", "m")], 400, "Ungültige"),
        ([("A", "-5.855", "m")], 400, "Ungültige"),
        ([("A", "-0.01", "m")] * 301, 400, "Höchstens 300"),
        ([("A", "-5.85", 999999)], 404, "nicht gefunden"),
    ],
)
def test_apply_invalid(setup, items, status, message):
    market = cats(setup)[0]
    r = uploaded(setup)
    out = apply(setup, r, *[item(n, a, market if c == "m" else c) for n, a, c in items])
    assert out.status_code == status, out.text
    assert message in out.json()["detail"]
    assert receipts(setup, "Markt")[0] == r
    assert tx(setup, "Markt")["category_id"] is None


def test_apply_rejects_huge_quantity(setup):
    r = uploaded(setup)
    for quantity in ("1e12", "1e1000000"):
        out = apply(setup, r, item("A", "-5.85", cats(setup)[0], quantity))
        assert out.status_code == 400


def test_category_changes_reach_items(setup):
    market, drinks, clothes = cats(setup)
    r = uploaded(setup)
    apply(setup, r, item("A", "-5.00", market), item("B", "-0.85", drinks))
    response = setup.post(f"/api/categories/{drinks}/merge", json={"target_id": clothes})
    assert response.status_code == 200
    assert [i["category_id"] for i in receipts(setup, "Markt")[0]["items"]] == [market, clothes]
    setup.delete(f"/api/categories/{clothes}")
    got = receipts(setup, "Markt")[0]["items"][1]
    assert (got["category_id"], got["category_source"]) == (None, None)
    # A deleted category is not proposed any more
    other = uploaded(setup, "Markt zwei", text_pdf(["Markt", "B 5,85", "SUMME 5,85"]))
    assert other["items"][0]["category_source"] is None


def test_delete_receipt_keeps_shares(setup):
    market, drinks, _ = cats(setup)
    r = uploaded(setup)
    apply(setup, r, item("A", "-5.00", market), item("B", "-0.85", drinks))
    response = setup.delete(f"/api/receipts/{r['id']}")
    assert response.status_code == 204
    assert receipts(setup, "Markt") == []
    t = tx(setup, "Markt")
    assert (len(t["splits"]), t["receipt_count"]) == (2, 0)
    assert setup.get(f"/api/receipts/{r['id']}/file").status_code == 404
    with SessionLocal() as db:
        assert db.scalars(select(ReceiptItem)).all() == []


def test_download_headers(setup):
    data = text_pdf(REWE)
    name = 'Bon "März"; x=1\r\nX-Evil: 1.pdf'
    r = upload(setup, "Markt", data, name=name)
    assert r.status_code == 201
    got = setup.get(f"/api/receipts/{r.json()['id']}/file")
    assert got.content == data
    assert got.headers["content-type"] == "application/pdf"
    assert got.headers["x-content-type-options"] == "nosniff"
    assert got.headers["cache-control"] == "private, no-store"
    assert "default-src 'none'" in got.headers["content-security-policy"]
    assert "x-evil" not in got.headers
    disposition = got.headers["content-disposition"]
    assert disposition.startswith('inline; filename="')
    assert disposition.split('filename="')[1].split('"')[0].isascii()
    assert unquote(disposition.split("filename*=UTF-8''")[1]) == r.json()["filename"]
    assert "\r" not in disposition and "\n" not in disposition


def test_file_data_is_not_loaded_with_lists(setup):
    uploaded(setup)
    with SessionLocal() as db:
        receipt = db.scalars(select(Receipt)).one()
        assert "data" not in receipt.__dict__


def assert_no_access(client: TestClient, transaction_id: int, receipt_id: int, category_id: int) -> None:
    files = {"file": ("a.pdf", b"%PDF-", "application/pdf")}
    body = {"items": [item("A", "-5.85", category_id)]}
    assert client.get(f"/api/transactions/{transaction_id}/receipts").status_code == 404
    response = client.post(f"/api/transactions/{transaction_id}/receipts", files=files)
    assert response.status_code == 404
    assert client.get(f"/api/receipts/{receipt_id}/file").status_code == 404
    response = client.put(f"/api/receipts/{receipt_id}/items", json=body)
    assert response.status_code == 404
    assert client.post(f"/api/receipts/{receipt_id}/read").status_code == 404
    response = client.delete(f"/api/receipts/{receipt_id}")
    assert response.status_code == 404


def test_private_account_and_learning_visibility(setup):
    market = cats(setup)[0]
    r = uploaded(setup)
    apply(setup, r, item("Geheim", "-5.85", market))
    setup.post("/api/users", json={"username": "kim", "display_name": "Kim", "password": "geheim123"})
    kim = TestClient(app)
    kim.post("/api/auth/login", json={"username": "kim", "password": "geheim123"})
    assert kim.get(f"/api/receipts/{r['id']}/file").status_code == 200
    private = setup.post("/api/accounts", json={"name": "Eigenes", "iban": "GB82WEST12345698765432"}).json()["id"]
    store(private, parsed("Privat", "-5.85", IBAN_FOREIGN, day=7))
    admin_id = setup.get("/api/auth/me").json()["id"]
    account = tx(setup, "Markt")["account_id"]
    setup.patch(f"/api/accounts/{account}", json={"shared": False, "member_ids": [admin_id]})

    assert_no_access(kim, r["transaction_id"], r["id"], market)
    # Kim uploads to the shared account: items from the hidden account are no source of proposals
    bon = text_pdf(["Markt", "Geheim 5,85", "SUMME 5,85"])
    theirs = upload(kim, "Privat", bon)
    assert theirs.status_code == 201
    assert theirs.json()["items"][0]["category_source"] is None
    assert receipts(setup, "Privat")[0]["items"][0]["category_source"] == "learned"


def test_other_household_has_no_access(setup):
    """Receipts are only reachable through accounts of the own household."""
    r = uploaded(setup)
    market = cats(setup)[0]
    with SessionLocal() as db:
        household = Household(name="Andere")
        db.add(household)
        db.flush()
        db.add(User(household_id=household.id, username="eve", display_name="Eve", password_hash="x"))
        db.commit()
        eve = db.scalars(select(User).where(User.username == "eve")).one()
        db.add(UserSession(token_hash=hash_token("eve"), user_id=eve.id, expires_at=datetime.now(UTC) + timedelta(1)))
        db.commit()
    stranger = TestClient(app, cookies={"budgie_session": "eve"})
    assert stranger.get("/api/auth/me").status_code == 200
    assert_no_access(stranger, r["transaction_id"], r["id"], market)


@pytest.mark.parametrize("change_category", [False, True])
def test_sign_change_of_a_manual_entry_flips_receipts(setup, change_category):
    r = setup.post("/api/transactions", json={"booking_date": "2026-11-05", "amount": "-5.85", "payee": "Hand"})
    assert r.status_code == 201, r.text
    transaction = r.json()["id"]
    pdf_receipt = uploaded(setup, "Hand")
    photo = uploaded(setup, "Hand", b"\xff\xd8\xff")  # no total, no items
    body: dict = {"amount": "5.85"}
    if change_category:
        market, drinks, _ = cats(setup)
        apply(setup, pdf_receipt, item("A", "-5.00", market), item("B", "-0.85", drinks))
        body["category_id"] = market  # removes the shares, so the amount may change
        pdf_receipt = receipts(setup, "Hand")[0]
    assert setup.patch(f"/api/transactions/{transaction}", json=body).status_code == 200
    after, other = receipts(setup, "Hand")
    assert Decimal(after["total"]) == -Decimal(pdf_receipt["total"]) == Decimal("5.85")
    assert [Decimal(i["amount"]) for i in after["items"]] == [-Decimal(i["amount"]) for i in pdf_receipt["items"]]
    assert (other["total"], other["items"]) == (None, photo["items"])
    # Same sign, other value: nothing flips
    setup.patch(f"/api/transactions/{transaction}", json={"amount": "7.00"})
    assert receipts(setup, "Hand")[0]["total"] == "5.85"


def form_pdf(*forms: tuple[bytes, list[int]]) -> bytes:
    """A one-page PDF with form XObjects: (content, numbers of the forms it references). Form 1 is on the page."""

    def xobjects(numbers: list[int]) -> bytes:
        font = b"/Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >>"
        return font + b" /XObject << %s >>" % b" ".join(b"/X%d %d 0 R" % (n, 4 + n) for n in numbers)

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 800] /Resources << %s >> /Contents 4 0 R >>" % xobjects([1]),
        b"<< /Length 8 >>\nstream\nq /X1 Do\nendstream",
    ]
    for content, references in forms:
        compressed = zlib.compress(content)
        objects.append(
            b"<< /Type /XObject /Subtype /Form /BBox [0 0 1 1] /Filter /FlateDecode /Resources << %s >> "
            b"/Length %d >>\nstream\n%s\nendstream" % (xobjects(references), len(compressed), compressed)
        )
    return assemble(objects)


FORM_TEXT = b"BT /F1 9 Tf 20 500 Td (Testmarkt) Tj 0 -12 Td (MILCH 5,85) Tj 0 -12 Td (SUMME 5,85) Tj ET"


def test_text_inside_a_form_is_read(setup):
    r = uploaded(setup, data=form_pdf((FORM_TEXT, [])))
    assert r["status"] == "parsed"
    assert [(i["name"], i["amount"]) for i in r["items"]] == [("MILCH", "-5.85")]


def test_too_many_form_calls_skip_the_fallback(monkeypatch):
    # Form 1 calls form 2 several times: the calls multiply with the nesting
    calls = b"q /X2 Do Q " * pdf.MAX_FORM_CALLS
    assert pdf.extract_text(form_pdf((calls, [2]), (FORM_TEXT, []))) == ""
    assert "MILCH" in pdf.extract_text(form_pdf((b"q /X2 Do Q " * 3, [2]), (FORM_TEXT, [])))
    # A form calling itself ends at the limit
    assert pdf.extract_text(form_pdf((b"q /X1 Do Q", [1]))) == ""
    # The bytes read through repeated calls are limited too
    monkeypatch.setattr(pdf, "MAX_CONTENT_BYTES", 1000)
    assert pdf.extract_text(form_pdf((b"q /X2 Do Q " * 20, [2]), (FORM_TEXT, []))) == ""


def test_form_xobjects_count_against_the_content_limit(monkeypatch):
    big = b" " * 2000
    monkeypatch.setattr(pdf, "MAX_CONTENT_BYTES", 3000)
    assert pdf.extract_text(form_pdf((big, []))) == ""
    # Nested forms add up
    with pytest.raises(pdf.UnreadablePdf, match="too large"):
        pdf.extract_text(form_pdf((big, [2]), (big, [])))
    # A form referencing itself or an earlier one is counted once
    assert pdf.extract_text(form_pdf((big, [1, 2]), (b"q Q", [1]))) == ""


def test_form_xobjects_depth_limit():
    chain = [(b"q Q", [n + 1]) for n in range(1, 5)] + [(b"q Q", [])]
    assert pdf.extract_text(form_pdf(*chain)) == ""
    chain = [(b"q Q", [n + 1]) for n in range(1, 6)] + [(b"q Q", [])]
    with pytest.raises(pdf.UnreadablePdf, match="deeply"):
        pdf.extract_text(form_pdf(*chain))


def test_upload_with_oversized_form_is_unreadable(setup, monkeypatch):
    monkeypatch.setattr(pdf, "MAX_CONTENT_BYTES", 100)
    assert uploaded(setup, data=form_pdf((b" " * 1000, [])))["status"] == "unreadable"
