"""Merchant accounts: Amazon export parser, matching of orders to transactions, API and import hook."""

import hashlib
import io
import os
import zipfile
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.db import SessionLocal
from app.importers.common import ParsedTransaction
from app.importers.store import store_transactions
from app.merchants import common
from app.merchants.amazon import UnknownFormatError, parse_date, parse_export, parse_number
from app.models import Account, Household, MerchantAccount, MerchantOrder, MerchantOrderItem, User

IBAN = "DE89 3704 0044 0532 0130 00"

# Old format (2025): quoted, original column order
OLD_CSV = (
    '"Website","Order ID","Order Date","Purchase Order Number","Currency","Unit Price","Unit Price Tax",'
    '"Shipping Charge","Total Discounts","Total Owed","Shipment Item Subtotal","Shipment Item Subtotal Tax",'
    '"ASIN","Product Condition","Quantity","Payment Instrument Type","Order Status","Shipment Status",'
    '"Ship Date","Shipping Option","Shipping Address","Billing Address","Carrier Name & Tracking Number",'
    '"Product Name","Gift Message","Gift Sender Name","Gift Recipient Contact Details"\n'
    '"Amazon.de","111-1111111-1111111","2025-03-04T10:11:12Z","Not Applicable","EUR","10.00","1.60","0","0",'
    '"11.60","10.00","1.60","B000TEST01","New","1","Visa - 1234","Closed","Shipped","2025-03-05T08:00:00Z",'
    '"std-de","Fake Person, Example Street 1","Fake Person, Example Street 1","DHL(DE0000000000)",'
    '"Test Widget, large","Not Available","Not Available","Not Available"\n'
    '"Amazon.de","111-1111111-1111111","2025-03-04T10:11:12Z","Not Applicable","EUR","5.00","0.80","0","0",'
    '"5.80","5.00","0.80","B000TEST02","New","2","Visa - 1234","Closed","Shipped","2025-03-07T08:00:00Z",'
    '"std-de","Fake Person","Fake Person","DHL(DE0000000001)","Test Gadget","Not Available","Not Available",'
    '"Not Available"\n'
    '"Amazon.de","222-2222222-2222222","2025-03-10 09:00:00 UTC","Not Applicable","EUR","20.00","3.20","0","0",'
    '"23.20","20.00","3.20","B000TEST03","New","1","Not Available","Cancelled","Cancelled","Not Available",'
    '"std-de","x","x","Not Available","Cancelled Thing","Not Available","Not Available","Not Available"\n'
)

# New format (Feb 2026): alphabetically sorted columns, renamed headers, unquoted
NEW_CSV = (
    "ASIN,Currency,Order Date,Order ID,Order Status,Original Quantity,Payment Method Type,Product Name,"
    "Ship Date,Total Amount,Website\n"
    "B000NEW001,EUR,2026-02-03T07:08:09.123Z,333-3333333-3333333,Closed,1,SEPA Direct Debit,Fake Lamp,"
    "2026-02-04T00:00:00Z,24.99,Amazon.de\n"
    "B000NEW002,EUR,2026-02-03T07:08:09.123Z,333-3333333-3333333,Closed,3,SEPA Direct Debit,Fake Cable,"
    "2026-02-06T00:00:00Z,9.00,Amazon.de\n"
)

REFUNDS_CSV = 'OrderId,AmountRefunded,Reason\n111-1111111-1111111,"5,80",Return\n111-1111111-1111111,2.00,Return\n'


def make_zip(files: dict[str, bytes | str], nested: dict[str, bytes] | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in files.items():
            zf.writestr(name, data)
        for name, data in (nested or {}).items():
            zf.writestr(name, data)
    return buf.getvalue()


# --- Parser ---------------------------------------------------------------


def test_parse_numbers():
    assert parse_number("12.99") == Decimal("12.99")
    assert parse_number("12,99") == Decimal("12.99")
    assert parse_number("1.234,56") == Decimal("1234.56")
    assert parse_number("1,234.56") == Decimal("1234.56")
    assert parse_number("€ 1.234,56 EUR") == Decimal("1234.56")
    assert parse_number("-5,00") == Decimal("-5.00")
    assert parse_number("1.234.567") == Decimal("1234567")
    assert parse_number("42") == Decimal("42")
    assert parse_number("Not Available") is None
    assert parse_number("") is None


def test_parse_dates():
    expected = date(2025, 3, 4)
    for text in (
        "2025-03-04",
        "2025-03-04T10:11:12Z",
        "2025-03-04T23:59:59.123Z",
        "2025-03-04 10:11:12 UTC",
        "04.03.2025",
        "03/04/2025",
    ):
        assert parse_date(text) == expected, text
    assert parse_date("Not Available") is None
    assert parse_date("31.02.2025") is None


def test_parse_old_format_quoted():
    parsed = parse_export(OLD_CSV.encode())
    assert [o.order_number for o in parsed.orders] == ["111-1111111-1111111", "222-2222222-2222222"]
    first = parsed.orders[0]
    assert first.order_date == date(2025, 3, 4)
    assert first.total == Decimal("17.40")
    assert first.status == "Closed" and first.payment_method == "Visa - 1234" and first.currency == "EUR"
    assert [i.name for i in first.items] == ["Test Widget, large", "Test Gadget"]
    assert first.items[0].asin == "B000TEST01"
    assert first.items[0].amount == Decimal("11.60")
    assert first.items[1].quantity == 2
    assert first.items[0].ship_date == date(2025, 3, 5)
    cancelled = parsed.orders[1]
    assert cancelled.status == "Cancelled"
    assert cancelled.payment_method == ""
    assert cancelled.items[0].ship_date is None


def test_parse_new_format_sorted_columns_unquoted():
    parsed = parse_export(NEW_CSV.encode())
    assert len(parsed.orders) == 1
    order = parsed.orders[0]
    assert order.order_number == "333-3333333-3333333"
    assert order.order_date == date(2026, 2, 3)
    assert order.total == Decimal("33.99")
    assert order.payment_method == "SEPA Direct Debit"
    assert [(i.name, i.quantity) for i in order.items] == [("Fake Lamp", 1), ("Fake Cable", 3)]


def test_parse_german_semicolon_cp1252():
    text = "Order ID;Order Date;Total Owed;Product Name\n444-4444444-4444444;04.03.2025;1.234,56;Küchenmaschine\n"
    order = parse_export(text.encode("cp1252")).orders[0]
    assert order.total == Decimal("1234.56")
    assert order.order_date == date(2025, 3, 4)
    assert order.items[0].name == "Küchenmaschine"


def test_parse_generic_csv():
    text = "order id,date,total,items\n555-5555555-5555555,2025-01-02,9.99,Fake Book\n"
    order = parse_export(text.encode()).orders[0]
    assert order.total == Decimal("9.99") and order.items[0].name == "Fake Book"


def test_parse_zip_with_nested_zip_and_refunds():
    inner = make_zip({"Retail.OrderHistory.1/Retail.OrderHistory.1.csv": OLD_CSV})
    outer = make_zip(
        {"readme.txt": "hello", "Retail.OrdersReturned.Payments.1/Retail.OrdersReturned.Payments.1.csv": REFUNDS_CSV},
        nested={"Your Orders.zip": inner},
    )
    parsed = parse_export(outer)
    assert len(parsed.orders) == 2
    assert parsed.refunds == {"111-1111111-1111111": Decimal("7.80")}


def test_parse_zip_uppercase_names_and_plain_order_history():
    raw = make_zip({"Your Orders/ORDER HISTORY 2.CSV": NEW_CSV})
    assert len(parse_export(raw).orders) == 1


def test_zip_member_too_large_is_skipped(monkeypatch):
    monkeypatch.setattr(common, "MAX_MEMBER_BYTES", 10)
    with pytest.raises(UnknownFormatError):
        parse_export(make_zip({"Retail.OrderHistory.1.csv": OLD_CSV}))


@pytest.mark.parametrize(
    "raw",
    [b"", b"hello world", b"a,b,c\n1,2,3\n", make_zip({"notes.txt": "x"}), b"PK\x03\x04broken"],
)
def test_parse_unknown_format(raw):
    with pytest.raises(UnknownFormatError):
        parse_export(raw)


def test_nested_zip_larger_than_the_member_limit_is_read(monkeypatch):
    inner = make_zip({"Retail.OrderHistory.1.csv": NEW_CSV, "padding.bin": os.urandom(20_000)})
    monkeypatch.setattr(common, "MAX_MEMBER_BYTES", 10_000)
    assert len(inner) > common.MAX_MEMBER_BYTES
    assert len(parse_export(make_zip({}, nested={"Your Orders.zip": inner})).orders) == 1


@pytest.mark.parametrize("budget", ["one archive", "both archives"])
def test_nested_zips_over_the_budget_are_skipped(monkeypatch, budget):
    first = make_zip({"Retail.OrderHistory.1.csv": NEW_CSV})
    second = make_zip({"Retail.OrderHistory.2.csv": OLD_CSV})
    outer = make_zip({}, nested={"first.zip": first, "second.zip": second})
    limit = len(first) if budget == "one archive" else len(first) + len(second)
    monkeypatch.setattr(common, "MAX_NESTED_TOTAL_BYTES", limit)
    assert len(parse_export(outer).orders) == (1 if budget == "one archive" else 3)


def test_total_csv_budget(monkeypatch):
    raw = make_zip({"Retail.OrderHistory.1.csv": NEW_CSV, "Retail.OrderHistory.2.csv": OLD_CSV})
    monkeypatch.setattr(common, "MAX_TOTAL_BYTES", len(NEW_CSV.encode()))
    assert len(parse_export(raw).orders) == 1


def test_irrelevant_members_are_not_decompressed(monkeypatch):
    opened = []
    original = zipfile.ZipFile.open

    def spy(self, member, mode="r", *args, **kwargs):
        if mode == "r":
            opened.append(member.filename)
        return original(self, member, mode, *args, **kwargs)

    raw = make_zip({"Photos/video.mp4": bytes(1_000_000), "other.csv": "a,b\n", "Order History.csv": NEW_CSV})
    monkeypatch.setattr(zipfile.ZipFile, "open", spy)
    assert len(parse_export(io.BytesIO(raw)).orders) == 1
    assert opened == ["Order History.csv"]


@pytest.mark.parametrize("name", ["Retail.OrderHistory.1.csv", "Your Orders.zip"])
def test_corrupt_member_is_skipped(name):
    content = make_zip({"Retail.OrderHistory.2.csv": OLD_CSV}) if name.endswith(".zip") else OLD_CSV.encode()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(name, content)
        zf.writestr("Order History.csv", NEW_CSV)
    raw = bytearray(buf.getvalue())
    start = 30 + len(name)  # compressed data of the first member, after its local file header
    raw[start : start + 8] = b"\xff" * 8
    assert [o.order_number for o in parse_export(bytes(raw)).orders] == ["333-3333333-3333333"]


def test_oversized_plain_csv(monkeypatch):
    monkeypatch.setattr(common, "MAX_MEMBER_BYTES", 10)
    with pytest.raises(common.FileTooLargeError):
        parse_export(OLD_CSV.encode())


# --- Helpers for DB and API tests -----------------------------------------


def parsed_tx(payee: str, amount: str, day: date, purpose: str = "", suffix: str = "") -> ParsedTransaction:
    return ParsedTransaction(
        booking_date=day,
        value_date=None,
        payee=payee,
        booking_text="Lastschrift",
        purpose=purpose,
        amount=Decimal(amount),
        currency="EUR",
        balance_after=None,
        dedup_hash=hashlib.sha256(f"{payee}|{amount}|{day}|{purpose}|{suffix}".encode()).hexdigest(),
    )


def store(account_id: int, *rows: ParsedTransaction) -> None:
    with SessionLocal() as db:
        account = db.get(Account, account_id)
        user = db.scalars(select(User)).first()
        assert account is not None and user is not None
        store_transactions(
            db, household_id=user.household_id, user_id=user.id, account=account, parsed=list(rows), source="fints"
        )
        db.commit()


@pytest.fixture
def account_id(admin, no_ai) -> int:
    return admin.post("/api/accounts", json={"name": "Giro", "iban": IBAN}).json()["id"]


@pytest.fixture
def merchant(admin) -> int:
    r = admin.post("/api/merchants", json={"kind": "amazon"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def upload(client, merchant_id: int, raw: bytes, name: str = "orders.csv"):
    return client.post(f"/api/merchants/{merchant_id}/import", files={"file": (name, raw)})


def tx_by_purpose(client) -> dict[str, dict]:
    return {t["purpose"]: t for t in client.get("/api/transactions").json()["items"]}


def orders_of(client, tx_id: int) -> list[dict]:
    r = client.get(f"/api/transactions/{tx_id}/orders")
    assert r.status_code == 200, r.text
    return r.json()


def add_orders(merchant_id: int, *orders: dict) -> None:
    """Inserts orders directly: {number, date, total, status?, items?: [(name, amount, ship_date)]}."""
    with SessionLocal() as db:
        for o in orders:
            order = MerchantOrder(
                merchant_account_id=merchant_id,
                order_number=o["number"],
                order_date=o["date"],
                total=Decimal(o["total"]),
                status=o.get("status", "Closed"),
            )
            order.items = [
                MerchantOrderItem(position=i, name=n, amount=Decimal(a), ship_date=s)
                for i, (n, a, s) in enumerate(o.get("items", []))
            ]
            db.add(order)
        db.commit()


# --- Matching -------------------------------------------------------------


def test_order_number_in_purpose_is_confirmed(admin, account_id, merchant):
    add_orders(merchant, {"number": "111-1111111-1111111", "date": date(2025, 3, 4), "total": "17.40"})
    store(account_id, parsed_tx("AMAZON PAYMENTS", "-99.99", date(2025, 3, 20), "RE 111-1111111-1111111 AMZN Mktp"))
    t = admin.get("/api/transactions").json()["items"][0]
    assert t["order_link"] == "confirmed"
    (link,) = orders_of(admin, t["id"])
    assert link["status"] == "confirmed" and link["method"] == "order_number"
    assert link["order"]["order_number"] == "111-1111111-1111111"


def test_order_number_with_wrapped_whitespace(admin, account_id, merchant):
    add_orders(merchant, {"number": "111-1111111-1111111", "date": date(2025, 3, 4), "total": "17.40"})
    store(account_id, parsed_tx("Amazon", "-5.00", date(2025, 3, 20), "AMZN Mktp 111-111\n1111-111 1111 Zahlung"))
    t = admin.get("/api/transactions").json()["items"][0]
    assert t["order_link"] == "confirmed"


def test_unknown_order_number_and_other_payee_are_ignored(admin, account_id, merchant):
    add_orders(merchant, {"number": "111-1111111-1111111", "date": date(2025, 3, 4), "total": "17.40"})
    store(
        account_id,
        parsed_tx("Amazon", "-5.00", date(2025, 3, 20), "999-9999999-9999999"),
        parsed_tx("REWE", "-17.40", date(2025, 3, 5), "111-1111111-1111111"),
    )
    assert all(t["order_link"] is None for t in admin.get("/api/transactions").json()["items"])


def test_amount_and_date_gives_suggestion(admin, account_id, merchant):
    add_orders(merchant, {"number": "111-1111111-1111111", "date": date(2025, 3, 4), "total": "17.40"})
    store(account_id, parsed_tx("AMAZON EU S.A R.L.", "-17.40", date(2025, 3, 8), "Lastschrift"))
    t = admin.get("/api/transactions").json()["items"][0]
    assert t["order_link"] == "suggested"
    (link,) = orders_of(admin, t["id"])
    assert link["status"] == "suggested" and link["method"] == "amount"


def test_amount_outside_date_window_or_credits_are_not_suggested(admin, account_id, merchant):
    add_orders(merchant, {"number": "111-1111111-1111111", "date": date(2025, 3, 4), "total": "17.40"})
    store(
        account_id,
        parsed_tx("Amazon", "-17.40", date(2025, 4, 5), "too late"),
        parsed_tx("Amazon", "-17.40", date(2025, 3, 1), "too early"),
        parsed_tx("Amazon", "17.40", date(2025, 3, 8), "credit"),
        parsed_tx("Amazon", "-17.41", date(2025, 3, 8), "other amount"),
    )
    assert all(t["order_link"] is None for t in admin.get("/api/transactions").json()["items"])


def test_per_shipment_amount(admin, account_id, merchant):
    add_orders(
        merchant,
        {
            "number": "111-1111111-1111111",
            "date": date(2025, 3, 4),
            "total": "30.00",
            "items": [("A", "10.00", date(2025, 3, 5)), ("B", "20.00", date(2025, 3, 9))],
        },
    )
    store(account_id, parsed_tx("Amazon", "-20.00", date(2025, 3, 10), "second shipment"))
    t = admin.get("/api/transactions").json()["items"][0]
    assert t["order_link"] == "suggested"


def test_ambiguous_amount_suggests_nothing_but_closest_date_wins(admin, account_id, merchant):
    add_orders(
        merchant,
        {"number": "111-1111111-1111111", "date": date(2025, 3, 4), "total": "10.00"},
        {"number": "222-2222222-2222222", "date": date(2025, 3, 4), "total": "10.00"},
        {"number": "333-3333333-3333333", "date": date(2025, 5, 1), "total": "7.00"},
        {"number": "444-4444444-4444444", "date": date(2025, 5, 3), "total": "7.00"},
    )
    store(
        account_id,
        parsed_tx("Amazon", "-10.00", date(2025, 3, 6), "tie"),
        parsed_tx("Amazon", "-7.00", date(2025, 5, 5), "closest"),
    )
    got = tx_by_purpose(admin)
    assert got["tie"]["order_link"] is None
    assert got["closest"]["order_link"] == "suggested"
    (link,) = orders_of(admin, got["closest"]["id"])
    assert link["order"]["order_number"] == "444-4444444-4444444"


def test_cancelled_orders_are_skipped(admin, account_id, merchant):
    add_orders(
        merchant, {"number": "111-1111111-1111111", "date": date(2025, 3, 4), "total": "10.00", "status": "Cancelled"}
    )
    store(account_id, parsed_tx("Amazon", "-10.00", date(2025, 3, 6), "x"))
    assert admin.get("/api/transactions").json()["items"][0]["order_link"] is None


def test_fully_paid_order_is_not_suggested_again(admin, account_id, merchant):
    add_orders(merchant, {"number": "111-1111111-1111111", "date": date(2025, 3, 4), "total": "10.00"})
    store(account_id, parsed_tx("Amazon", "-10.00", date(2025, 3, 6), "paid 111-1111111-1111111"))
    store(account_id, parsed_tx("Amazon", "-10.00", date(2025, 3, 7), "second payment"))
    assert tx_by_purpose(admin)["second payment"]["order_link"] is None


def test_refund_is_linked_by_order_number(admin, account_id, merchant):
    add_orders(merchant, {"number": "111-1111111-1111111", "date": date(2025, 3, 4), "total": "17.40"})
    store(account_id, parsed_tx("Amazon", "17.40", date(2025, 3, 20), "Erstattung 111-1111111-1111111"))
    t = admin.get("/api/transactions").json()["items"][0]
    assert t["order_link"] == "confirmed"


def test_rejected_pair_is_not_suggested_again(admin, account_id, merchant):
    add_orders(merchant, {"number": "111-1111111-1111111", "date": date(2025, 3, 4), "total": "17.40"})
    store(account_id, parsed_tx("Amazon", "-17.40", date(2025, 3, 8), "x"))
    t = admin.get("/api/transactions").json()["items"][0]
    (link,) = orders_of(admin, t["id"])
    resp = admin.delete(f"/api/order-links/{link['link_id']}")
    assert resp.status_code == 204
    assert orders_of(admin, t["id"]) == []
    # a re-import triggers matching for all transactions again
    assert upload(admin, merchant, OLD_CSV.encode()).status_code == 200
    assert orders_of(admin, t["id"]) == []
    assert admin.get("/api/transactions").json()["items"][0]["order_link"] is None


# --- API ------------------------------------------------------------------


def test_requires_login(client):
    assert client.get("/api/merchants").status_code == 401


def test_merchant_crud(admin):
    created = admin.post("/api/merchants", json={}).json()
    assert created["kind"] == "amazon" and created["name"] == "Amazon" and created["match_pattern"] == "amazon|amzn"
    assert created["orders_count"] == 0 and created["first_order_date"] is None
    assert admin.post("/api/merchants", json={"match_pattern": "("}).status_code == 400
    assert admin.post("/api/merchants", json={"kind": "ebay"}).status_code == 422

    r = admin.patch(f"/api/merchants/{created['id']}", json={"name": "Amazon privat", "match_pattern": "amzn"})
    assert r.status_code == 200 and r.json()["name"] == "Amazon privat" and r.json()["match_pattern"] == "amzn"
    assert admin.patch(f"/api/merchants/{created['id']}", json={"match_pattern": "["}).status_code == 400
    assert [m["id"] for m in admin.get("/api/merchants").json()] == [created["id"]]

    resp = admin.delete(f"/api/merchants/{created['id']}")

    assert resp.status_code == 204
    assert admin.get("/api/merchants").json() == []
    resp = admin.delete(f"/api/merchants/{created['id']}")
    assert resp.status_code == 404


def test_error_messages_are_translated(admin):
    r = admin.delete("/api/merchants/999", headers={"Accept-Language": "en"})
    assert r.status_code == 404 and r.json()["detail"] == "Merchant account not found"
    r = admin.delete("/api/merchants/999")
    assert r.json()["detail"] == "Händlerkonto nicht gefunden"


def test_import_is_idempotent_and_reports(admin, account_id, merchant):
    store(
        account_id,
        parsed_tx("AMAZON PAYMENTS", "-1.00", date(2025, 3, 20), "RE 111-1111111-1111111"),
        parsed_tx("AMAZON EU", "-5.80", date(2025, 3, 21), "Lastschrift"),
    )
    raw = make_zip({"Retail.OrderHistory.1.csv": OLD_CSV, "Retail.CustomerReturns.1.csv": REFUNDS_CSV})
    r = upload(admin, merchant, raw, "export.zip")
    assert r.status_code == 200, r.text
    assert r.json() == {
        "orders_total": 2,
        "orders_new": 2,
        "orders_updated": 0,
        "items": 3,
        "refunds": 1,
        "links_confirmed": 1,
        "links_suggested": 1,  # 5.80 is the subtotal of the second shipment
    }
    again = upload(admin, merchant, raw, "export.zip").json()
    assert again["orders_new"] == 0 and again["orders_updated"] == 2 and again["items"] == 3
    assert again["links_confirmed"] == 0 and again["links_suggested"] == 0

    (m,) = admin.get("/api/merchants").json()
    assert m["orders_count"] == 2 and m["linked_count"] == 1 and m["suggested_count"] == 1
    assert m["first_order_date"] == "2025-03-04" and m["last_order_date"] == "2025-03-10"
    assert m["last_import_at"] is not None

    with SessionLocal() as db:
        assert len(db.scalars(select(MerchantOrderItem)).all()) == 3  # replaced, not duplicated


def test_import_suggests_by_amount_and_shows_order_details(admin, account_id, merchant):
    store(account_id, parsed_tx("AMAZON EU", "-17.40", date(2025, 3, 8), "Lastschrift"))
    assert upload(admin, merchant, make_zip({"Retail.OrderHistory.1.csv": OLD_CSV})).json()["links_suggested"] == 1
    t = admin.get("/api/transactions").json()["items"][0]
    (link,) = orders_of(admin, t["id"])
    order = link["order"]
    assert order["merchant_name"] == "Amazon" and order["order_date"] == "2025-03-04"
    assert Decimal(str(order["total"])) == Decimal("17.40")
    assert order["payment_method"] == "Visa - 1234" and order["refunded"] is None
    assert [i["name"] for i in order["items"]] == ["Test Widget, large", "Test Gadget"]
    assert order["items"][0]["asin"] == "B000TEST01" and order["items"][0]["ship_date"] == "2025-03-05"
    assert set(link) == {"link_id", "status", "method", "order"}


def test_import_unknown_format(admin, merchant):
    r = upload(admin, merchant, b"foo,bar\n1,2\n", "x.csv")
    assert r.status_code == 400
    assert "Bestellexport" in r.json()["detail"]
    assert upload(admin, 9999, OLD_CSV.encode()).status_code == 404


def test_import_too_large(admin, merchant, monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "max_merchant_upload_bytes", 10)
    r = upload(admin, merchant, OLD_CSV.encode())
    assert r.status_code == 413
    assert r.json()["detail"] == "Datei ist zu groß (maximal 10 B)"


def test_import_oversized_plain_csv(admin, merchant, monkeypatch):
    monkeypatch.setattr(common, "MAX_MEMBER_BYTES", 1024)
    r = admin.post(
        f"/api/merchants/{merchant}/import",
        files={"file": ("orders.csv", OLD_CSV.encode())},
        headers={"Accept-Language": "en"},
    )
    assert r.status_code == 413
    assert r.json()["detail"] == "The file is too large (maximum 1 KB)"


def test_import_archive_larger_than_the_csv_upload_limit(admin, merchant, monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "max_upload_bytes", 1024)
    # Incompressible padding, large enough to be spooled to disk by the multipart parser
    raw = make_zip({"Photos/video.mp4": os.urandom(2 * 1024 * 1024), "Retail.OrderHistory.1.csv": OLD_CSV})
    r = upload(admin, merchant, raw, "Your Orders.zip")
    assert r.status_code == 200, r.text
    assert r.json()["orders_new"] == 2
    # Bank CSV uploads keep the smaller limit
    r = admin.post("/api/imports/csv/preview", files={"file": ("bank.csv", bytes(1025))})
    assert r.status_code == 413
    assert r.json()["detail"] == "Datei ist zu groß (maximal 1 KB)"


def test_order_search(admin, merchant):
    upload(admin, merchant, OLD_CSV.encode())
    orders = admin.get(f"/api/merchants/{merchant}/orders").json()
    assert [o["order_number"] for o in orders] == ["222-2222222-2222222", "111-1111111-1111111"]
    first = orders[1]
    assert first["item_count"] == 2 and first["first_item"] == "Test Widget, large" and first["linked"] is False
    assert set(first) == {
        "id",
        "order_number",
        "order_date",
        "total",
        "currency",
        "status",
        "item_count",
        "first_item",
        "counterparty",
        "linked",
    }
    by_name = admin.get(f"/api/merchants/{merchant}/orders", params={"q": "gadget"}).json()
    assert [o["order_number"] for o in by_name] == ["111-1111111-1111111"]
    by_number = admin.get(f"/api/merchants/{merchant}/orders", params={"q": "222-2222"}).json()
    assert len(by_number) == 1
    by_amount = admin.get(f"/api/merchants/{merchant}/orders", params={"amount": "17.40"}).json()
    assert [o["order_number"] for o in by_amount] == ["111-1111111-1111111"]
    assert len(admin.get(f"/api/merchants/{merchant}/orders", params={"limit": 1}).json()) == 1


def test_confirm_reject_and_manual_link(admin, account_id, merchant):
    upload(admin, merchant, OLD_CSV.encode())
    store(
        account_id,
        parsed_tx("AMAZON EU", "-17.40", date(2025, 3, 8), "suggest me"),
        parsed_tx("PayPal", "-3.33", date(2025, 3, 9), "no pattern match"),
    )
    got = tx_by_purpose(admin)
    suggested, other = got["suggest me"], got["no pattern match"]
    (link,) = orders_of(admin, suggested["id"])

    confirmed = admin.post(f"/api/order-links/{link['link_id']}/confirm")
    assert confirmed.status_code == 200 and confirmed.json()["status"] == "confirmed"
    assert tx_by_purpose(admin)["suggest me"]["order_link"] == "confirmed"
    assert admin.get(f"/api/merchants/{merchant}/orders", params={"amount": "17.40"}).json()[0]["linked"] is True

    # manual link of a transaction the matcher ignored
    order_id = admin.get(f"/api/merchants/{merchant}/orders", params={"q": "222-2222"}).json()[0]["id"]
    r = admin.post(f"/api/transactions/{other['id']}/orders", json={"order_id": order_id})
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "confirmed" and r.json()["method"] == "manual"
    assert tx_by_purpose(admin)["no pattern match"]["order_link"] == "confirmed"
    # linking again is idempotent
    assert admin.post(f"/api/transactions/{other['id']}/orders", json={"order_id": order_id}).status_code == 201
    assert len(orders_of(admin, other["id"])) == 1

    # reject, then link manually again: rejected becomes confirmed/manual
    resp = admin.delete(f"/api/order-links/{r.json()['link_id']}")
    assert resp.status_code == 204
    assert orders_of(admin, other["id"]) == []
    again = admin.post(f"/api/transactions/{other['id']}/orders", json={"order_id": order_id})
    assert again.json()["status"] == "confirmed" and again.json()["method"] == "manual"

    assert admin.post("/api/order-links/9999/confirm").status_code == 404
    resp = admin.delete("/api/order-links/9999")
    assert resp.status_code == 404
    assert admin.post(f"/api/transactions/{other['id']}/orders", json={"order_id": 9999}).status_code == 404
    assert admin.get("/api/transactions/9999/orders").status_code == 404


def test_confirmed_links_sort_before_suggested(admin, account_id, merchant):
    add_orders(
        merchant,
        {"number": "111-1111111-1111111", "date": date(2025, 3, 4), "total": "10.00"},
        {"number": "222-2222222-2222222", "date": date(2025, 3, 1), "total": "99.00"},
    )
    store(account_id, parsed_tx("Amazon", "-10.00", date(2025, 3, 6), "mixed"))
    t = admin.get("/api/transactions").json()["items"][0]
    order_id = admin.get(f"/api/merchants/{merchant}/orders", params={"q": "222-"}).json()[0]["id"]
    admin.post(f"/api/transactions/{t['id']}/orders", json={"order_id": order_id})
    links = orders_of(admin, t["id"])
    assert [x["status"] for x in links] == ["confirmed", "suggested"]
    assert admin.get(f"/api/transactions/{t['id']}").json()["order_link"] == "confirmed"


def test_changing_pattern_reruns_matching(admin, account_id, merchant):
    add_orders(merchant, {"number": "111-1111111-1111111", "date": date(2025, 3, 4), "total": "17.40"})
    store(account_id, parsed_tx("Versandhandel XY", "-17.40", date(2025, 3, 8), "x"))
    assert admin.get("/api/transactions").json()["items"][0]["order_link"] is None
    admin.patch(f"/api/merchants/{merchant}", json={"match_pattern": "versandhandel"})
    assert admin.get("/api/transactions").json()["items"][0]["order_link"] == "suggested"


def test_deleting_merchant_removes_orders_and_links(admin, account_id, merchant):
    upload(admin, merchant, OLD_CSV.encode())
    store(account_id, parsed_tx("Amazon", "-1.00", date(2025, 3, 8), "111-1111111-1111111"))
    t = admin.get("/api/transactions").json()["items"][0]
    assert t["order_link"] == "confirmed"
    resp = admin.delete(f"/api/merchants/{merchant}")
    assert resp.status_code == 204
    assert admin.get("/api/transactions").json()["items"][0]["order_link"] is None
    with SessionLocal() as db:
        assert db.scalars(select(MerchantOrder)).all() == []


def test_household_isolation(admin, account_id):
    with SessionLocal() as db:
        other = Household(name="Andere Familie")
        db.add(other)
        db.flush()
        foreign = MerchantAccount(household_id=other.id, kind="amazon", name="Fremd", match_pattern="amazon")
        db.add(foreign)
        db.flush()
        order = MerchantOrder(
            merchant_account_id=foreign.id, order_number="999-9999999-9999999", order_date=date(2025, 3, 4), total=1
        )
        db.add(order)
        db.commit()
        foreign_id, order_id = foreign.id, order.id

    assert admin.get("/api/merchants").json() == []
    assert admin.patch(f"/api/merchants/{foreign_id}", json={"name": "x"}).status_code == 404
    resp = admin.delete(f"/api/merchants/{foreign_id}")
    assert resp.status_code == 404
    assert upload(admin, foreign_id, OLD_CSV.encode()).status_code == 404
    assert admin.get(f"/api/merchants/{foreign_id}/orders").status_code == 404

    # the foreign order cannot be linked, nor matched by its number
    store(account_id, parsed_tx("Amazon", "-1.00", date(2025, 3, 8), "999-9999999-9999999"))
    t = admin.get("/api/transactions").json()["items"][0]
    assert t["order_link"] is None
    assert admin.post(f"/api/transactions/{t['id']}/orders", json={"order_id": order_id}).status_code == 404


# --- Hook in store_transactions -------------------------------------------


def test_import_hook_without_merchants_is_a_noop(admin, account_id):
    store(account_id, parsed_tx("Amazon", "-1.00", date(2025, 3, 8), "111-1111111-1111111"))
    t = admin.get("/api/transactions").json()["items"][0]
    assert t["order_link"] is None
    assert orders_of(admin, t["id"]) == []


def test_import_hook_links_only_new_transactions(admin, account_id, merchant):
    add_orders(merchant, {"number": "111-1111111-1111111", "date": date(2025, 3, 4), "total": "17.40"})
    store(account_id, parsed_tx("Amazon", "-17.40", date(2025, 3, 8), "first", suffix="a"))
    t = admin.get("/api/transactions").json()["items"][0]
    (link,) = orders_of(admin, t["id"])
    admin.delete(f"/api/order-links/{link['link_id']}")  # reject
    store(account_id, parsed_tx("Amazon", "-5.00", date(2025, 3, 9), "second", suffix="b"))
    # the earlier, rejected transaction is untouched by the second import
    assert orders_of(admin, t["id"]) == []
    assert tx_by_purpose(admin)["second"]["order_link"] is None


# --- Review after an import -----------------------------------------------


def review(client, merchant_id: int) -> dict:
    r = client.get(f"/api/merchants/{merchant_id}/review")
    assert r.status_code == 200, r.text
    return r.json()


def test_review_lists_suggestions_and_open_orders_with_candidates(admin, account_id, merchant):
    add_orders(
        merchant,
        {
            "number": "111-1111111-1111111",
            "date": date(2025, 3, 4),
            "total": "17.40",
            "items": [("Lamp", "17.40", None)],
        },
        # two orders and two debits of the same amount: automatic matching skips it, the review offers both
        {"number": "222-2222222-2222222", "date": date(2025, 3, 10), "total": "9.99"},
        {"number": "333-3333333-3333333", "date": date(2025, 3, 10), "total": "9.99"},
        {"number": "444-4444444-4444444", "date": date(2025, 3, 11), "total": "55.00"},  # nothing booked
        {"number": "555-5555555-5555555", "date": date(2025, 3, 12), "total": "7.77", "status": "Cancelled"},
        {"number": "666-6666666-6666666", "date": date(2020, 1, 1), "total": "1.00"},  # before the bank data
    )
    store(
        account_id,
        parsed_tx("AMAZON EU", "-17.40", date(2025, 3, 8), "sure suggestion"),
        parsed_tx("AMAZON EU", "-9.99", date(2025, 3, 12), "first of two", suffix="a"),
        parsed_tx("AMAZON EU", "-9.99", date(2025, 3, 14), "second of two", suffix="b"),
        parsed_tx("REWE", "-9.99", date(2025, 3, 13), "other merchant"),
        parsed_tx("AMAZON EU", "-7.77", date(2025, 3, 13), "cancelled order"),
    )
    data = review(admin, merchant)
    assert data["suggestions_count"] == 1 and data["open_orders_count"] == 3
    (sug,) = data["suggestions"]
    assert sug["order"]["order_number"] == "111-1111111-1111111" and sug["order"]["items"][0]["name"] == "Lamp"
    assert sug["transaction"]["purpose"] == "sure suggestion" and sug["transaction"]["account_name"] == "Giro"
    *ambiguous, nothing = data["open_orders"]
    assert sorted(o["order"]["order_number"] for o in ambiguous) == ["222-2222222-2222222", "333-3333333-3333333"]
    for o in ambiguous:
        assert [c["purpose"] for c in o["candidates"]] == ["first of two", "second of two"]  # closest date first
    assert nothing["order"]["order_number"] == "444-4444444-4444444" and nothing["candidates"] == []


def test_review_does_not_offer_rejected_or_linked_pairs(admin, account_id, merchant):
    add_orders(
        merchant,
        {"number": "222-2222222-2222222", "date": date(2025, 3, 10), "total": "9.99"},
        {"number": "333-3333333-3333333", "date": date(2025, 3, 10), "total": "9.99"},
    )
    store(
        account_id,
        parsed_tx("AMAZON EU", "-9.99", date(2025, 3, 12), "only one"),
        parsed_tx("AMAZON EU", "-1.00", date(2025, 3, 1), "range start"),
        parsed_tx("AMAZON EU", "-1.00", date(2025, 3, 30), "range end"),
    )
    data = review(admin, merchant)
    assert data["suggestions"] == []  # ambiguous: no suggestion, two open orders sharing one candidate
    assert [len(o["candidates"]) for o in data["open_orders"]] == [1, 1]

    tx_id = tx_by_purpose(admin)["only one"]["id"]
    order_id = next(o["order"]["id"] for o in data["open_orders"] if o["order"]["order_number"].startswith("222"))
    admin.post(f"/api/transactions/{tx_id}/orders", json={"order_id": order_id})
    data = review(admin, merchant)  # the transaction is taken now
    assert [o["order"]["order_number"] for o in data["open_orders"]] == ["333-3333333-3333333"]
    assert data["open_orders"][0]["candidates"] == []

    # rejecting removes the link; the pair is not offered again
    link_id = orders_of(admin, tx_id)[0]["link_id"]
    admin.delete(f"/api/order-links/{link_id}")
    by_number = {o["order"]["order_number"]: o for o in review(admin, merchant)["open_orders"]}
    assert by_number["222-2222222-2222222"]["candidates"] == []
    assert len(by_number["333-3333333-3333333"]["candidates"]) == 1


def test_review_paypal_skips_orders_not_funded_by_the_bank(admin, account_id):
    pp = admin.post("/api/merchants", json={"kind": "paypal"}).json()["id"]
    with SessionLocal() as db:
        for number, method in (("AAAAAAAAAAAAAAAAA", "Bankkonto"), ("BBBBBBBBBBBBBBBBB", "PayPal-Guthaben")):
            db.add(
                MerchantOrder(
                    merchant_account_id=pp,
                    order_number=number,
                    order_date=date(2025, 3, 10),
                    total=Decimal("20.00"),
                    payment_method=method,
                    counterparty="Musterladen GmbH",
                )
            )
        db.commit()
    store(
        account_id,
        parsed_tx("PayPal Europe", "-3.00", date(2025, 3, 1), "x"),
        parsed_tx("PayPal", "-1.00", date(2025, 3, 30), "y"),
    )
    data = review(admin, pp)
    assert [o["order"]["order_number"] for o in data["open_orders"]] == ["AAAAAAAAAAAAAAAAA"]


def test_review_is_household_scoped(admin, account_id, merchant):
    add_orders(merchant, {"number": "111-1111111-1111111", "date": date(2025, 3, 4), "total": "17.40"})
    store(account_id, parsed_tx("AMAZON EU", "-17.40", date(2025, 3, 8), "mine"))
    with SessionLocal() as db:
        other = Household(name="Andere Familie")
        db.add(other)
        db.flush()
        foreign = MerchantAccount(household_id=other.id, kind="amazon", name="Fremd", match_pattern="amazon")
        db.add(foreign)
        db.commit()
        foreign_id = foreign.id
    assert admin.get(f"/api/merchants/{foreign_id}/review").status_code == 404
    assert admin.post(f"/api/merchants/{foreign_id}/review/confirm", json={}).status_code == 404
    assert admin.get(f"/api/merchants/{foreign_id}/orders/1/transactions").status_code == 404
    # an order of another merchant account is not found below this merchant
    foreign_order = admin.get(f"/api/merchants/{merchant}/orders").json()[0]["id"]
    other_merchant = admin.post("/api/merchants", json={"kind": "amazon", "name": "Zweit"}).json()["id"]
    assert admin.get(f"/api/merchants/{other_merchant}/orders/{foreign_order}/transactions").status_code == 404
    assert review(admin, other_merchant) == {
        "suggestions": [],
        "open_orders": [],
        "suggestions_count": 0,
        "open_orders_count": 0,
    }


def test_confirm_all_confirms_only_this_merchants_suggestions(admin, account_id, merchant):
    pp = admin.post("/api/merchants", json={"kind": "paypal"}).json()["id"]
    add_orders(
        merchant,
        {"number": "111-1111111-1111111", "date": date(2025, 3, 4), "total": "17.40"},
        {"number": "222-2222222-2222222", "date": date(2025, 3, 5), "total": "8.00"},
    )
    with SessionLocal() as db:
        db.add(
            MerchantOrder(
                merchant_account_id=pp,
                order_number="CCCCCCCCCCCCCCCCC",
                order_date=date(2025, 3, 6),
                total=Decimal("5.00"),
                counterparty="Musterladen GmbH",
            )
        )
        db.commit()
    store(
        account_id,
        parsed_tx("AMAZON EU", "-17.40", date(2025, 3, 8), "a1"),
        parsed_tx("AMAZON EU", "-8.00", date(2025, 3, 9), "a2"),
        parsed_tx("PayPal Europe", "-5.00", date(2025, 3, 8), "p1"),
    )
    assert review(admin, pp)["suggestions_count"] == 1
    sugs = review(admin, merchant)["suggestions"]
    assert len(sugs) == 2

    # only the given ids; foreign ids and unknown ids are ignored
    paypal_link = review(admin, pp)["suggestions"][0]["link_id"]
    r = admin.post(
        f"/api/merchants/{merchant}/review/confirm", json={"link_ids": [sugs[0]["link_id"], paypal_link, 9999]}
    )
    assert r.json() == {"confirmed": 1, "skipped": 0}
    assert review(admin, pp)["suggestions_count"] == 1

    r = admin.post(f"/api/merchants/{merchant}/review/confirm", json={})  # all that are left
    assert r.json() == {"confirmed": 1, "skipped": 0}
    got = tx_by_purpose(admin)
    assert got["a1"]["order_link"] == "confirmed" and got["a2"]["order_link"] == "confirmed"
    assert got["p1"]["order_link"] == "suggested"
    assert admin.post(f"/api/merchants/{merchant}/review/confirm", json={}).json() == {"confirmed": 0, "skipped": 0}


def test_confirm_all_recategorizes_paypal_transactions(admin, account_id, monkeypatch):
    from app.routers import merchants as router

    seen: list[set[int]] = []
    monkeypatch.setattr(router, "categorize_linked", lambda db, household_id, ids: seen.append(set(ids)))
    pp = admin.post("/api/merchants", json={"kind": "paypal"}).json()["id"]
    with SessionLocal() as db:
        db.add(
            MerchantOrder(
                merchant_account_id=pp,
                order_number="CCCCCCCCCCCCCCCCC",
                order_date=date(2025, 3, 6),
                total=Decimal("5.00"),
                counterparty="Musterladen GmbH",
            )
        )
        db.commit()
    store(account_id, parsed_tx("PayPal Europe", "-5.00", date(2025, 3, 8), "p1"))
    tx_id = tx_by_purpose(admin)["p1"]["id"]
    assert admin.post(f"/api/merchants/{pp}/review/confirm", json={}).json() == {"confirmed": 1, "skipped": 0}
    assert seen == [{tx_id}]
    assert tx_by_purpose(admin)["p1"]["linked_merchant"] == "Musterladen GmbH"


def test_order_transaction_search(admin, account_id, merchant):
    add_orders(
        merchant,
        {
            "number": "111-1111111-1111111",
            "date": date(2025, 3, 4),
            "total": "17.40",
            "items": [("A", "10.00", date(2025, 3, 5)), ("B", "7.40", date(2025, 3, 20))],
        },
    )
    store(
        account_id,
        parsed_tx("Lastschrift X", "-17.40", date(2025, 6, 1), "far away"),
        parsed_tx("Lastschrift Y", "-17.40", date(2025, 3, 20), "near", suffix="a"),
        parsed_tx("Lastschrift Z", "-10.00", date(2025, 3, 21), "partial shipment"),
        parsed_tx("Kaufhaus Muster", "-3.00", date(2025, 2, 1), "Gutschein 4711"),
        parsed_tx("Kaufhaus Muster", "3.00", date(2025, 2, 2), "Gutschein 4711 Gutschrift"),
    )
    order_id = admin.get(f"/api/merchants/{merchant}/orders").json()[0]["id"]
    url = f"/api/merchants/{merchant}/orders/{order_id}/transactions"
    same = admin.get(url).json()
    assert [t["purpose"] for t in same] == ["near", "partial shipment", "far away"]  # closest date first
    assert same[0]["account_name"] == "Giro" and same[0]["amount"] == "-17.40"
    found = admin.get(url, params={"q": "gutschein"}).json()
    assert [t["purpose"] for t in found] == ["Gutschein 4711"]  # debits only
    assert len(admin.get(url, params={"q": "lastschrift", "limit": 2}).json()) == 2
    assert admin.get(f"/api/merchants/{merchant}/orders/9999/transactions").status_code == 404


def test_confirm_all_skips_conflicting_suggestions(admin, account_id, merchant):
    add_orders(
        merchant,
        # one order, two debits of the same amount: only one can be its payment
        {"number": "111-1111111-1111111", "date": date(2025, 3, 4), "total": "9.99"},
        # shipment split: different amounts on one order are fine
        {
            "number": "222-2222222-2222222",
            "date": date(2025, 3, 5),
            "total": "17.40",
            "items": [("A", "10.00", date(2025, 3, 6)), ("B", "7.40", date(2025, 3, 20))],
        },
        # one booking, two orders at different distances: the order closer in date wins, no conflict
        {"number": "333-3333333-3333333", "date": date(2025, 3, 7), "total": "3.33"},
    )
    store(
        account_id,
        parsed_tx("AMAZON EU", "-9.99", date(2025, 3, 6), "dup a", suffix="a"),
        parsed_tx("AMAZON EU", "-9.99", date(2025, 3, 8), "dup b", suffix="b"),
        parsed_tx("AMAZON EU", "-10.00", date(2025, 3, 7), "part 1"),
        parsed_tx("AMAZON EU", "-7.40", date(2025, 3, 21), "part 2"),
        parsed_tx("AMAZON EU", "-3.33", date(2025, 3, 9), "single"),
    )
    sugs = {s["transaction"]["purpose"]: s for s in review(admin, merchant)["suggestions"]}
    assert {p: s["conflict"] for p, s in sugs.items()} == {
        "dup a": True,
        "dup b": True,
        "part 1": False,
        "part 2": False,
        "single": False,
    }
    r = admin.post(f"/api/merchants/{merchant}/review/confirm", json={})
    assert r.json() == {"confirmed": 3, "skipped": 2}
    got = tx_by_purpose(admin)
    assert got["dup a"]["order_link"] == "suggested" and got["dup b"]["order_link"] == "suggested"
    assert got["part 1"]["order_link"] == "confirmed" and got["single"]["order_link"] == "confirmed"

    # explicit ids confirm what was asked, also conflicting ones
    r = admin.post(f"/api/merchants/{merchant}/review/confirm", json={"link_ids": [sugs["dup a"]["link_id"]]})
    assert r.json() == {"confirmed": 1, "skipped": 0}
    assert tx_by_purpose(admin)["dup a"]["order_link"] == "confirmed"
    # the competing suggestion remains and is no longer a conflict (the order is paid, a single one is left)
    (left,) = review(admin, merchant)["suggestions"]
    assert left["transaction"]["purpose"] == "dup b" and left["conflict"] is False


def test_transaction_with_two_suggestions_is_a_conflict(admin, account_id, merchant):
    add_orders(
        merchant,
        {"number": "111-1111111-1111111", "date": date(2025, 3, 4), "total": "9.99"},
    )
    store(account_id, parsed_tx("AMAZON EU", "-9.99", date(2025, 3, 6), "x"))
    (link,) = orders_of(admin, tx_by_purpose(admin)["x"]["id"])
    tx_id = tx_by_purpose(admin)["x"]["id"]
    add_orders(merchant, {"number": "444-4444444-4444444", "date": date(2025, 3, 5), "total": "50.00"})
    with SessionLocal() as db:
        from app.models import OrderLinkMethod, OrderLinkStatus, TransactionOrderLink

        order = db.scalars(select(MerchantOrder).where(MerchantOrder.order_number == "444-4444444-4444444")).one()
        db.add(
            TransactionOrderLink(
                transaction_id=tx_id,
                order_id=order.id,
                method=OrderLinkMethod.amount,
                status=OrderLinkStatus.suggested,
            )
        )
        db.commit()
    assert link["status"] == "suggested"
    assert [s["conflict"] for s in review(admin, merchant)["suggestions"]] == [True, True]
    assert admin.post(f"/api/merchants/{merchant}/review/confirm", json={}).json() == {"confirmed": 0, "skipped": 2}


@pytest.mark.parametrize("q", ["%", "_", "\\"])
def test_search_wildcards_are_literal(admin, account_id, merchant, q):
    add_orders(
        merchant,
        {"number": "111", "date": date(2025, 3, 4), "total": "1.00", "items": [("Plain", "1.00", None)]},
        {"number": "222", "date": date(2025, 3, 5), "total": "2.00", "items": [(f"With {q} sign", "2.00", None)]},
    )
    store(
        account_id,
        parsed_tx("Plain", "-1.00", date(2025, 3, 5), "plain"),
        parsed_tx("Shop", "-2.00", date(2025, 3, 6), f"with {q} sign"),
    )
    orders = admin.get(f"/api/merchants/{merchant}/orders", params={"q": q}).json()
    assert [o["order_number"] for o in orders] == ["222"]
    url = f"/api/merchants/{merchant}/orders/{orders[0]['id']}/transactions"
    assert [t["purpose"] for t in admin.get(url, params={"q": q}).json()] == [f"with {q} sign"]
