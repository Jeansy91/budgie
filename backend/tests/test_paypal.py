"""PayPal merchant accounts: activity report parser, matching, real merchant in transactions and AI."""

import csv
import io
import os
import subprocess
import sys
import zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.engine import make_url

from app.ai import service as ai
from app.config import get_settings
from app.db import SessionLocal, engine
from app.merchants import common, paypal
from app.merchants.common import UnknownFormatError, parse_date, slash_order
from app.models import MerchantOrder, MerchantOrderItem, Transaction

from .conftest import find_category
from .test_merchants import IBAN, NEW_CSV, orders_of, parsed_tx, store, upload

DE_HEADER = [
    "Datum",
    "Uhrzeit",
    "Zeitzone",
    "Name",
    "Typ",
    "Status",
    "Währung",
    "Brutto",
    "Entgelt",
    "Netto",
    "Absender E-Mail-Adresse",
    "Empfänger E-Mail-Adresse",
    "Transaktionscode",
    "Artikelbezeichnung",
    "Zugehöriger Transaktionscode",
    "Rechnungsnummer",
    "Bankreferenz",
    "Zahlungsquelle",
    "Auswirkung auf Guthaben",
    "Guthaben",
    "Betreff",
    "Hinweis",
]
EN_HEADER = [
    "Date",
    "Time",
    "TimeZone",
    "Name",
    "Type",
    "Status",
    "Currency",
    "Gross",
    "Fee",
    "Net",
    "From Email Address",
    "To Email Address",
    "Transaction ID",
    "Item Title",
    "Reference Txn ID",
    "Invoice Number",
    "Bank Reference ID",
    "Payment Source",
    "Balance Impact",
    "Balance",
    "Subject",
    "Note",
]
SECRET = "kunde.geheim@example.org"  # must never reach the database
NOTE = "Lieferung an Hinterhof Nr. 7"


def code(n: int) -> str:
    return f"TX{n:015d}"  # 17 characters like PayPal's


def make_row(header: list[str], **f: str) -> list[str]:
    """Row for the German or English header; keys are the English field names below."""
    names = dict(zip(EN_HEADER, header, strict=True))
    keys = {
        "date": "Date",
        "name": "Name",
        "type": "Type",
        "status": "Status",
        "currency": "Currency",
        "gross": "Gross",
        "txid": "Transaction ID",
        "item": "Item Title",
        "ref": "Reference Txn ID",
        "bank": "Bank Reference ID",
        "source": "Payment Source",
        "impact": "Balance Impact",
    }
    values = {names[v]: f.get(k, "") for k, v in keys.items()}
    values[names["Time"]] = "10:11:12"
    values[names["TimeZone"]] = "CET"
    values[names["From Email Address"]] = SECRET
    values[names["To Email Address"]] = "shop@example.org"
    values[names["Note"]] = NOTE
    values[names["Subject"]] = "Betreff geheim"
    values[names["Fee"]] = "0,00"
    return [values.get(h, "") for h in header]


def to_csv(header: list[str], rows: list[list[str]], delimiter: str = ",") -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=delimiter, quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    writer.writerow(header)
    writer.writerows(rows)
    return buf.getvalue()


def de(**f: str) -> list[str]:
    return make_row(DE_HEADER, **f)


def en(**f: str) -> list[str]:
    return make_row(EN_HEADER, **f)


# A German report: a bank-funded purchase with funding row and refund, a direct-debit purchase,
# a cancelled payment, and rows that are not purchases
DE_ROWS = [
    de(
        date="04.03.2026",
        name="Muster Shop GmbH",
        type="Express-Zahlung",
        status="Abgeschlossen",
        currency="EUR",
        gross="-25,00",
        txid=code(1),
        item="Kaffeemaschine",
        impact="Soll",
    ),
    de(
        date="04.03.2026",
        type="Bankgutschrift auf PayPal-Konto",
        status="Abgeschlossen",
        currency="EUR",
        gross="25,00",
        txid=code(2),
        ref=code(1),
        bank="1234567890123",
        impact="Haben",
    ),
    de(
        date="06.03.2026",
        name="Beispiel Versand",
        type="Zahlung im Einzugsverfahren mit Zahlungsrechnung",
        status="Abgeschlossen",
        currency="EUR",
        gross="-1.234,56",
        txid=code(3),
        impact="Soll",
    ),
    de(
        date="10.03.2026",
        name="Muster Shop GmbH",
        type="Rückzahlung",
        status="Abgeschlossen",
        currency="EUR",
        gross="10,00",
        txid=code(4),
        ref=code(1),
        impact="Haben",
    ),
    de(
        date="11.03.2026",
        name="Alt Shop",
        type="Allgemeine Zahlung",
        status="Storniert",
        currency="EUR",
        gross="-5,00",
        txid=code(5),
        impact="Soll",
    ),
    de(
        date="12.03.2026",
        name="Autorisierter Shop",
        type="Allgemeine Zahlung",
        status="Ausstehend",
        currency="EUR",
        gross="-50,00",
        txid=code(6),
        impact="Memo",
    ),
    de(
        date="12.03.2026",
        name="Bank",
        type="Allgemeine Abbuchung – Bankkonto",
        status="Abgeschlossen",
        currency="EUR",
        gross="-100,00",
        txid=code(7),
        impact="Soll",
    ),
    de(
        date="13.03.2026",
        name="Freund",
        type="Allgemeine Zahlung",
        status="Abgeschlossen",
        currency="EUR",
        gross="20,00",
        txid=code(8),
        impact="Haben",
    ),
    de(
        date="14.03.2026",
        name="Guthaben Laden",
        type="Handyzahlung",
        status="Abgeschlossen",
        currency="EUR",
        gross="-3,50",
        txid=code(9),
        source="PayPal-Guthaben",
        impact="Soll",
    ),
]


def german_report(delimiter: str = ",") -> str:
    return to_csv(DE_HEADER, DE_ROWS, delimiter)


def assert_german_report(parsed):
    orders = {o.order_number: o for o in parsed.orders}
    assert list(orders) == [code(1), code(3), code(5), code(9)]
    shop = orders[code(1)]
    assert (shop.counterparty, shop.total, shop.currency, shop.status) == (
        "Muster Shop GmbH",
        Decimal("25.00"),
        "EUR",
        "Abgeschlossen",
    )
    assert shop.order_date == date(2026, 3, 4)
    assert shop.bank_reference == "1234567890123" and shop.payment_method == "Bank"
    assert [i.name for i in shop.items] == ["Kaffeemaschine"]
    assert parsed.refunds == {code(1): Decimal("10.00")}
    direct = orders[code(3)]
    assert direct.total == Decimal("1234.56") and direct.payment_method == "Bank" and direct.items == []
    assert direct.bank_reference is None
    assert orders[code(5)].status == "Storniert"
    assert orders[code(9)].payment_method == "PayPal-Guthaben"


# --- Parser ---------------------------------------------------------------


def test_parse_german_report_with_bom():
    parsed = paypal.parse_export(("﻿" + german_report()).encode("utf-8"))
    assert_german_report(parsed)


@pytest.mark.parametrize("delimiter", [",", ";", "\t"])
@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "cp1252"])
def test_parse_delimiters_and_encodings(delimiter, encoding):
    assert_german_report(paypal.parse_export(german_report(delimiter).encode(encoding)))


def test_parse_headers_with_trailing_spaces_and_reordered_columns():
    header = [h + " " for h in reversed(DE_HEADER)]
    rows = [list(reversed(r)) for r in DE_ROWS]
    assert_german_report(paypal.parse_export(to_csv(header, rows).encode()))


def test_parse_english_report_with_currency_conversion():
    rows = [
        en(
            date="03/05/2026",
            name="Example Store Inc",
            type="Express Checkout Payment",
            status="Completed",
            currency="USD",
            gross="-30.00",
            txid=code(1),
            item="Fake Gadget",
            impact="Debit",
        ),
        en(
            date="03/05/2026",
            type="General Currency Conversion",
            status="Completed",
            currency="EUR",
            gross="-27.50",
            txid=code(2),
            ref=code(1),
            impact="Debit",
        ),
        en(
            date="03/05/2026",
            type="General Currency Conversion",
            status="Completed",
            currency="USD",
            gross="30.00",
            txid=code(3),
            ref=code(1),
            impact="Credit",
        ),
        en(
            date="03/05/2026",
            type="Bank Deposit to PP Account",
            status="Completed",
            currency="EUR",
            gross="27.50",
            txid=code(4),
            ref=code(1),
            bank="9876543210987",
            impact="Credit",
        ),
        en(
            date="03/25/2026",
            name="Example Store Inc",
            type="Payment Refund",
            status="Completed",
            currency="USD",
            gross="15.00",
            txid=code(5),
            ref=code(1),
            impact="Credit",
        ),
        en(
            date="03/26/2026",
            name="Plain Seller",
            type="General Payment",
            status="Completed",
            currency="GBP",
            gross="-8.00",
            txid=code(6),
            source="Balance",
            impact="Debit",
        ),
    ]
    parsed = paypal.parse_export(to_csv(EN_HEADER, rows).encode())
    first, plain = parsed.orders
    assert first.order_date == date(2026, 3, 5)  # month first: 03/25 cannot be day first
    assert (first.total, first.currency, first.bank_reference) == (Decimal("27.50"), "EUR", "9876543210987")
    assert first.counterparty == "Example Store Inc" and first.payment_method == "Bank"
    assert parsed.refunds == {code(1): Decimal("13.75")}  # half of the payment, in euros
    # without a conversion row the foreign amount stays what it is
    assert (plain.total, plain.currency, plain.payment_method) == (Decimal("8.00"), "GBP", "Balance")


def test_conversion_falls_back_to_the_bank_funding_amount():
    rows = [
        en(
            name="Example Store Inc",
            type="General Payment",
            currency="USD",
            gross="-30.00",
            txid=code(1),
            date="2026-03-05",
        ),
        en(
            type="Bank Deposit to PP Account",
            currency="EUR",
            gross="27.10",
            txid=code(2),
            ref=code(1),
            date="2026-03-05",
        ),
    ]
    (order,) = paypal.parse_export(to_csv(EN_HEADER, rows).encode()).orders
    assert (order.total, order.currency) == (Decimal("27.10"), "EUR")


def test_funding_row_may_point_either_way():
    rows = [
        de(
            name="Muster Shop GmbH",
            type="Allgemeine Zahlung",
            currency="EUR",
            gross="-9,99",
            txid=code(1),
            ref=code(2),
            date="01.03.2026",
        ),
        de(
            type="Bankgutschrift auf PayPal-Konto",
            currency="EUR",
            gross="9,99",
            txid=code(2),
            bank="1112223334445",
            date="01.03.2026",
        ),
    ]
    (order,) = paypal.parse_export(to_csv(DE_HEADER, rows).encode()).orders
    assert order.bank_reference == "1112223334445" and order.payment_method == "Bank"


@pytest.mark.parametrize(
    ("header", "values", "expected"),
    [
        (DE_HEADER, ["04/03/2026"], date(2026, 3, 4)),  # German headers: day first
        (DE_HEADER, ["03/25/2026", "04/03/2026"], date(2026, 4, 3)),  # unambiguous value decides
        (EN_HEADER, ["04/03/2026"], date(2026, 4, 3)),  # English headers: month first
        (EN_HEADER, ["25/03/2026", "04/03/2026"], date(2026, 3, 4)),
        (EN_HEADER, ["2026-03-04"], date(2026, 3, 4)),
    ],
)
def test_slash_date_order(header, values, expected):
    rows = [
        make_row(header, name="Muster Shop GmbH", type="x", currency="EUR", gross="-1,00", txid=code(i), date=v)
        for i, v in enumerate(values, 1)
    ]
    parsed = paypal.parse_export(to_csv(header, rows).encode())
    assert parsed.orders[-1].order_date == expected


def test_parse_date_helpers():
    assert parse_date("04/03/2026") == date(2026, 4, 3)
    assert parse_date("04/03/2026", day_first=True) == date(2026, 3, 4)
    assert parse_date("13/03/2026") == date(2026, 3, 13)
    assert parse_date("02/30/2026") is None
    assert slash_order(["04/03/2026"], True) and not slash_order(["04/03/2026"])


def test_unknown_payment_types_are_tolerated():
    rows = [
        de(
            name="Neuer Typ GmbH",
            type="Irgendeine neue Zahlungsart",
            currency="EUR",
            gross="-4,00",
            txid=code(1),
            date="01.03.2026",
        ),
        de(name="", type="Allgemeine Zahlung", currency="EUR", gross="-4,00", txid=code(2), date="01.03.2026"),
        de(
            name="Gebühr GmbH", type="Allgemeine Gebühr", currency="EUR", gross="-0,30", txid=code(3), date="01.03.2026"
        ),
        de(name="Ohne Datum", type="Allgemeine Zahlung", currency="EUR", gross="-1,00", txid=code(4), date=""),
    ]
    assert [o.order_number for o in paypal.parse_export(to_csv(DE_HEADER, rows).encode()).orders] == [code(1)]


def zip_of(files: dict[str, bytes | str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return buf.getvalue()


def test_parse_zip_with_several_csv_files_and_nested_zip():
    half = len(DE_ROWS) // 2
    # the funding row is in another file than its payment
    first = to_csv(DE_HEADER, DE_ROWS[:1] + DE_ROWS[half:])
    second = to_csv(DE_HEADER, DE_ROWS[1:half])
    inner = zip_of({"Download2.CSV": second})
    parsed = paypal.parse_export(zip_of({"Download1.csv": first, "notes.txt": "x", "more.zip": inner}))
    shop = next(o for o in parsed.orders if o.order_number == code(1))
    assert shop.bank_reference == "1234567890123"
    assert len(parsed.orders) == 4


def test_zip_member_too_large_is_skipped(monkeypatch):
    monkeypatch.setattr(common, "MAX_MEMBER_BYTES", 10)
    with pytest.raises(UnknownFormatError):
        paypal.parse_export(zip_of({"Download.csv": german_report()}))


@pytest.mark.parametrize(
    "raw",
    [b"", b"hello", NEW_CSV.encode(), b"a,b,c\n1,2,3\n", zip_of({"notes.txt": "x"}), b"PK\x03\x04broken"],
)
def test_parse_unknown_format(raw):
    with pytest.raises(UnknownFormatError):
        paypal.parse_export(raw)


# --- Helpers for DB and API tests -----------------------------------------


@pytest.fixture
def account_id(admin, no_ai) -> int:
    return admin.post("/api/accounts", json={"name": "Giro", "iban": IBAN}).json()["id"]


@pytest.fixture
def merchant(admin) -> int:
    r = admin.post("/api/merchants", json={"kind": "paypal"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


PAYPAL_PAYEE = "PayPal Europe S.a.r.l. et Cie S.C.A"


def pp_tx(amount: str, day: date, purpose: str = "", suffix: str = ""):
    return parsed_tx(PAYPAL_PAYEE, amount, day, purpose, suffix)


def add_payments(merchant_id: int, *payments: dict) -> None:
    """Inserts PayPal payments directly: {number, date, total, counterparty?, bank?, method?, status?, currency?}."""
    with SessionLocal() as db:
        for p in payments:
            db.add(
                MerchantOrder(
                    merchant_account_id=merchant_id,
                    order_number=p["number"],
                    order_date=p["date"],
                    total=Decimal(p["total"]),
                    currency=p.get("currency", "EUR"),
                    status=p.get("status", "Abgeschlossen"),
                    payment_method=p.get("method", "Bank"),
                    counterparty=p.get("counterparty"),
                    bank_reference=p.get("bank"),
                )
            )
        db.commit()


def tx_list(client, **params) -> dict[str, dict]:
    return {t["purpose"]: t for t in client.get("/api/transactions", params=params).json()["items"]}


# --- Matching -------------------------------------------------------------


def test_bank_reference_in_purpose_is_a_sure_link(admin, account_id, merchant):
    add_payments(
        merchant,
        {
            "number": code(1),
            "date": date(2026, 3, 4),
            "total": "25.00",
            "counterparty": "Muster Shop GmbH",
            "bank": "1234567890123",
        },
    )
    store(
        account_id,
        pp_tx(
            "-99.00", date(2026, 3, 9), "1234567890123 PP.1234.PP . MUSTER SHOP, Ihr Einkauf bei Muster Shop GmbH", "a"
        ),
        pp_tx("-98.00", date(2026, 3, 9), "1234 5678 90123 PP.1234.PP\nMUSTER", "b"),
        pp_tx("-97.00", date(2026, 3, 9), "1234567890124 other reference", "c"),
    )
    got = tx_list(admin)
    plain = got["1234567890123 PP.1234.PP . MUSTER SHOP, Ihr Einkauf bei Muster Shop GmbH"]
    assert plain["order_link"] == "confirmed" and plain["linked_merchant"] == "Muster Shop GmbH"
    (link,) = orders_of(admin, plain["id"])
    assert link["status"] == "confirmed" and link["method"] == "order_number"
    assert link["order"]["merchant_kind"] == "paypal" and link["order"]["counterparty"] == "Muster Shop GmbH"
    assert got["1234 5678 90123 PP.1234.PP\nMUSTER"]["order_link"] == "confirmed"  # wrapped
    assert got["1234567890124 other reference"]["order_link"] is None


def test_transaction_code_in_purpose_is_a_sure_link(admin, account_id, merchant):
    add_payments(
        merchant, {"number": code(1), "date": date(2026, 3, 4), "total": "25.00", "counterparty": "Muster Shop GmbH"}
    )
    store(account_id, pp_tx("-1.00", date(2026, 3, 9), f"Zahlung {code(1).lower()} bei PayPal"))
    assert admin.get("/api/transactions").json()["items"][0]["order_link"] == "confirmed"


def test_shared_bank_reference_is_ambiguous(admin, account_id, merchant):
    add_payments(
        merchant,
        {"number": code(1), "date": date(2026, 3, 4), "total": "25.00", "bank": "1234567890123"},
        {"number": code(2), "date": date(2026, 3, 4), "total": "10.00", "bank": "1234567890123"},
    )
    store(account_id, pp_tx("-50.00", date(2026, 3, 9), "1234567890123"))
    assert admin.get("/api/transactions").json()["items"][0]["order_link"] is None


def test_amount_and_date_gives_suggestion_within_window(admin, account_id, merchant):
    add_payments(
        merchant, {"number": code(1), "date": date(2026, 3, 10), "total": "25.00", "counterparty": "Muster Shop GmbH"}
    )
    store(
        account_id,
        pp_tx("-25.00", date(2026, 3, 9), "day before"),
        pp_tx("-25.00", date(2026, 3, 20), "ten days after"),
        pp_tx("-25.00", date(2026, 3, 8), "too early"),
        pp_tx("-25.00", date(2026, 3, 21), "too late"),
        pp_tx("25.00", date(2026, 3, 12), "credit"),
        pp_tx("-25.01", date(2026, 3, 12), "other amount"),
    )
    got = tx_list(admin)
    assert {k: v["order_link"] for k, v in got.items()} == {
        "day before": "suggested",
        "ten days after": "suggested",
        "too early": None,
        "too late": None,
        "credit": None,
        "other amount": None,
    }
    assert got["day before"]["linked_merchant"] is None  # only confirmed links name the merchant
    (link,) = orders_of(admin, got["day before"]["id"])
    assert link["status"] == "suggested" and link["method"] == "amount"


def test_counterparty_in_purpose_breaks_ties(admin, account_id, merchant):
    add_payments(
        merchant,
        {"number": code(1), "date": date(2026, 3, 10), "total": "25.00", "counterparty": "Muster Shop GmbH"},
        {"number": code(2), "date": date(2026, 3, 10), "total": "25.00", "counterparty": "Beispiel Versand"},
        {"number": code(3), "date": date(2026, 5, 10), "total": "9.00", "counterparty": "Shop A"},
        {"number": code(4), "date": date(2026, 5, 10), "total": "9.00", "counterparty": "Shop B"},
    )
    store(
        account_id,
        pp_tx("-25.00", date(2026, 3, 11), "Ihr Einkauf bei Beispiel Versand"),
        pp_tx("-25.00", date(2026, 3, 11), "Ihr Einkauf bei jemand anderem", "x"),
        pp_tx("-9.00", date(2026, 5, 11), "Ihr Einkauf bei Shop A"),  # no distinctive word: still a tie
    )
    got = tx_list(admin)
    assert got["Ihr Einkauf bei Beispiel Versand"]["order_link"] == "suggested"
    (link,) = orders_of(admin, got["Ihr Einkauf bei Beispiel Versand"]["id"])
    assert link["order"]["order_number"] == code(2) and link["order"]["counterparty"] == "Beispiel Versand"
    assert got["Ihr Einkauf bei jemand anderem"]["order_link"] is None
    assert got["Ihr Einkauf bei Shop A"]["order_link"] is None


def test_counterparty_prefers_over_closer_date(admin, account_id, merchant):
    add_payments(
        merchant,
        {"number": code(1), "date": date(2026, 3, 10), "total": "25.00", "counterparty": "Muster Shop GmbH"},
        {"number": code(2), "date": date(2026, 3, 4), "total": "25.00", "counterparty": "Beispiel Versand"},
    )
    store(account_id, pp_tx("-25.00", date(2026, 3, 11), "Beispiel Versand"))
    (link,) = orders_of(admin, admin.get("/api/transactions").json()["items"][0]["id"])
    assert link["order"]["order_number"] == code(2)


def test_closest_date_wins_without_counterparty_hint(admin, account_id, merchant):
    add_payments(
        merchant,
        {"number": code(1), "date": date(2026, 3, 10), "total": "7.00", "counterparty": "Muster Shop GmbH"},
        {"number": code(2), "date": date(2026, 3, 12), "total": "7.00", "counterparty": "Beispiel Versand"},
    )
    store(account_id, pp_tx("-7.00", date(2026, 3, 13), "Lastschrift"))
    (link,) = orders_of(admin, admin.get("/api/transactions").json()["items"][0]["id"])
    assert link["order"]["order_number"] == code(2)


def test_balance_card_cancelled_and_foreign_payments_are_skipped(admin, account_id, merchant):
    add_payments(
        merchant,
        {"number": code(1), "date": date(2026, 3, 10), "total": "1.00", "method": "PayPal-Guthaben"},
        {"number": code(2), "date": date(2026, 3, 10), "total": "2.00", "method": "Visa-Kreditkarte"},
        {"number": code(3), "date": date(2026, 3, 10), "total": "3.00", "status": "Storniert"},
        {"number": code(4), "date": date(2026, 3, 10), "total": "4.00", "status": "Denied"},
        {"number": code(5), "date": date(2026, 3, 10), "total": "5.00", "currency": "USD"},
        {"number": code(6), "date": date(2026, 3, 10), "total": "6.00", "method": ""},  # unknown funding: allowed
        {"number": code(7), "date": date(2026, 3, 10), "total": "7.00", "method": "Balance"},
    )
    store(account_id, *(pp_tx(f"-{n}.00", date(2026, 3, 11), f"debit {n}") for n in range(1, 8)))
    got = tx_list(admin)
    assert {k: v["order_link"] for k, v in got.items()} == {
        "debit 1": None,
        "debit 2": None,
        "debit 3": None,
        "debit 4": None,
        "debit 5": None,
        "debit 6": "suggested",
        "debit 7": None,
    }


def test_fully_paid_and_rejected_payments_are_not_suggested_again(admin, account_id, merchant):
    add_payments(merchant, {"number": code(1), "date": date(2026, 3, 10), "total": "25.00", "bank": "1234567890123"})
    store(account_id, pp_tx("-25.00", date(2026, 3, 11), "1234567890123"))
    store(account_id, pp_tx("-25.00", date(2026, 3, 12), "second", "b"))
    assert tx_list(admin)["second"]["order_link"] is None


def test_other_payees_are_ignored(admin, account_id, merchant):
    add_payments(merchant, {"number": code(1), "date": date(2026, 3, 10), "total": "25.00"})
    store(account_id, parsed_tx("REWE", "-25.00", date(2026, 3, 11), "Lastschrift"))
    assert admin.get("/api/transactions").json()["items"][0]["order_link"] is None


# --- API ------------------------------------------------------------------


def test_merchant_kinds_and_defaults(admin):
    created = admin.post("/api/merchants", json={"kind": "paypal"}).json()
    assert (created["kind"], created["name"], created["match_pattern"]) == ("paypal", "PayPal", "paypal")
    amazon = admin.post("/api/merchants", json={"name": "Amazon privat"}).json()
    assert (amazon["kind"], amazon["name"], amazon["match_pattern"]) == ("amazon", "Amazon privat", "amazon|amzn")
    assert admin.post("/api/merchants", json={"kind": "ebay"}).status_code == 422


def test_import_links_and_names_the_real_merchant(admin, account_id, merchant):
    store(
        account_id,
        pp_tx("-25.00", date(2026, 3, 5), "1234567890123 PP.1234.PP . MUSTER SHOP"),
        pp_tx("-1234.56", date(2026, 3, 8), "Ihr Einkauf bei Beispiel Versand"),
        pp_tx("-3.50", date(2026, 3, 15), "no match"),
    )
    r = upload(admin, merchant, ("﻿" + german_report()).encode(), "Download.CSV")
    assert r.status_code == 200, r.text
    assert r.json() == {
        "orders_total": 4,
        "orders_new": 4,
        "orders_updated": 0,
        "items": 1,
        "refunds": 1,
        "links_confirmed": 1,
        "links_suggested": 1,  # 3.50 was paid from the PayPal balance and is not suggested
    }
    again = upload(admin, merchant, german_report().encode()).json()
    assert again["orders_new"] == 0 and again["orders_updated"] == 4 and again["links_confirmed"] == 0

    got = tx_list(admin)
    sure = got["1234567890123 PP.1234.PP . MUSTER SHOP"]
    assert sure["order_link"] == "confirmed" and sure["linked_merchant"] == "Muster Shop GmbH"
    assert admin.get(f"/api/transactions/{sure['id']}").json()["linked_merchant"] == "Muster Shop GmbH"
    suggested = got["Ihr Einkauf bei Beispiel Versand"]
    assert suggested["order_link"] == "suggested" and suggested["linked_merchant"] is None
    assert got["no match"]["order_link"] is None

    (link,) = orders_of(admin, sure["id"])
    order = link["order"]
    assert (
        order["order_number"] == code(1) and order["merchant_name"] == "PayPal" and order["merchant_kind"] == "paypal"
    )
    assert Decimal(str(order["refunded"])) == Decimal("10.00") and order["payment_method"] == "Bank"
    assert [i["name"] for i in order["items"]] == ["Kaffeemaschine"]

    # confirming makes the real merchant visible
    (sug_link,) = orders_of(admin, suggested["id"])
    assert admin.post(f"/api/order-links/{sug_link['link_id']}/confirm").status_code == 200
    assert tx_list(admin)["Ihr Einkauf bei Beispiel Versand"]["linked_merchant"] == "Beispiel Versand"

    (m,) = admin.get("/api/merchants").json()
    assert m["orders_count"] == 4 and m["linked_count"] == 2


def test_nothing_private_is_stored(admin, merchant):
    assert upload(admin, merchant, german_report().encode()).status_code == 200
    with SessionLocal() as db:
        stored = []
        for model in (MerchantOrder, MerchantOrderItem):
            for row in db.scalars(select(model)):
                stored += [str(getattr(row, c.key)) for c in model.__table__.columns]
    blob = "\n".join(stored)
    assert "@" not in blob and "example.org" not in blob and NOTE not in blob and "geheim" not in blob


def test_import_unknown_format_names_the_paypal_csv(admin, merchant):
    r = upload(admin, merchant, NEW_CSV.encode(), "orders.csv")
    assert r.status_code == 400 and "PayPal" in r.json()["detail"]
    r = admin.post(
        f"/api/merchants/{merchant}/import", files={"file": ("x.csv", b"a,b\n1,2\n")}, headers={"Accept-Language": "en"}
    )
    assert "PayPal activity report" in r.json()["detail"]


def test_amazon_merchant_still_rejects_paypal_files(admin):
    amazon_id = admin.post("/api/merchants", json={"kind": "amazon"}).json()["id"]
    r = upload(admin, amazon_id, german_report().encode())
    assert r.status_code == 400 and "Bestellexport" in r.json()["detail"]


def test_search_finds_the_counterparty(admin, account_id, merchant):
    store(
        account_id, pp_tx("-25.00", date(2026, 3, 5), "1234567890123"), pp_tx("-4.00", date(2026, 3, 6), "other", "b")
    )
    upload(admin, merchant, german_report().encode())
    assert [t["purpose"] for t in admin.get("/api/transactions", params={"q": "muster shop"}).json()["items"]] == [
        "1234567890123"
    ]
    assert admin.get("/api/transactions", params={"q": "beispiel"}).json()["total"] == 0  # suggestion only
    orders = admin.get(f"/api/merchants/{merchant}/orders", params={"q": "Beispiel Versand"}).json()
    assert [(o["order_number"], o["counterparty"]) for o in orders] == [(code(3), "Beispiel Versand")]
    assert orders[0]["first_item"] is None and orders[0]["item_count"] == 0


def test_manual_link_names_the_merchant_and_patch_keeps_it(admin, account_id, merchant):
    store(account_id, pp_tx("-4.00", date(2026, 3, 6), "no reference"))
    upload(admin, merchant, german_report().encode())
    t = admin.get("/api/transactions").json()["items"][0]
    order_id = admin.get(f"/api/merchants/{merchant}/orders", params={"q": "Muster"}).json()[0]["id"]
    assert admin.post(f"/api/transactions/{t['id']}/orders", json={"order_id": order_id}).status_code == 201
    patched = admin.patch(f"/api/transactions/{t['id']}", json={"custom_name": "Kaffee"}).json()["transaction"]
    assert patched["linked_merchant"] == "Muster Shop GmbH" and patched["custom_name"] == "Kaffee"
    resp = admin.delete(f"/api/order-links/{orders_of(admin, t['id'])[0]['link_id']}")
    assert resp.status_code == 204
    assert admin.get(f"/api/transactions/{t['id']}").json()["linked_merchant"] is None


# --- AI -------------------------------------------------------------------


def test_tx_text_replaces_the_payment_service_by_the_counterparty():
    t = Transaction(
        payee=PAYPAL_PAYEE,
        booking_text="Lastschrift",
        purpose="PP.1234.PP",
        amount=Decimal("-5"),
        booking_date=date(2026, 3, 5),
    )
    plain = ai.tx_text(t)
    assert plain.payee == PAYPAL_PAYEE and plain.purpose == "PP.1234.PP"
    real = ai.tx_text(t, "REWE Markt GmbH")
    assert real.payee == "REWE Markt GmbH" and real.purpose == "PP.1234.PP"
    assert real.booking_text == "Lastschrift" and real.amount == Decimal("-5")


def test_counterparties_are_looked_up_in_batch(admin, account_id, merchant):
    store(account_id, pp_tx("-25.00", date(2026, 3, 5), "1234567890123"), pp_tx("-4.00", date(2026, 3, 6), "x", "b"))
    upload(admin, merchant, german_report().encode())
    ids = [t["id"] for t in admin.get("/api/transactions").json()["items"]]
    with SessionLocal() as db:
        assert set(ai.counterparties(db, ids).values()) == {"Muster Shop GmbH"}
        assert ai.counterparties(db, []) == {}


@pytest.fixture
def rewe_account(admin) -> int:
    assert get_settings().ai_enabled
    return admin.post("/api/accounts", json={"name": "Giro", "iban": IBAN}).json()["id"]


def rewe_report(txid: str = code(1)) -> bytes:
    rows = [
        de(
            date="04.03.2026",
            name="REWE Markt GmbH",
            type="Allgemeine Zahlung",
            status="Abgeschlossen",
            currency="EUR",
            gross="-25,00",
            txid=txid,
            impact="Soll",
        ),
        de(
            date="04.03.2026",
            type="Bankgutschrift auf PayPal-Konto",
            currency="EUR",
            gross="25,00",
            txid=code(99),
            ref=txid,
            bank="1234567890123",
            impact="Haben",
        ),
    ]
    return to_csv(DE_HEADER, rows).encode()


def looks_like_supermarket(t: dict, supermarket: int) -> bool:
    """The real merchant is a supermarket: assigned, or at least suggested (the PayPal payee dilutes the text)."""
    return supermarket in (t["category_id"], t["suggested_category_id"])


def test_import_recategorizes_with_the_real_merchant(admin, rewe_account, merchant):
    supermarket = find_category(admin, "Lebensmittel", "Supermarkt")
    store(rewe_account, pp_tx("-25.00", date(2026, 3, 5), "1234567890123 PP.1234.PP"))
    before = admin.get("/api/transactions").json()["items"][0]
    assert not looks_like_supermarket(before, supermarket)
    assert upload(admin, merchant, rewe_report()).json()["links_confirmed"] == 1
    after = admin.get("/api/transactions").json()["items"][0]
    assert looks_like_supermarket(after, supermarket)
    assert after["category_source"] != "model" or after["category_id"] == supermarket


def test_new_transactions_use_the_merchant_known_from_an_earlier_import(admin, rewe_account, merchant):
    supermarket = find_category(admin, "Lebensmittel", "Supermarkt")
    upload(admin, merchant, rewe_report())
    store(rewe_account, pp_tx("-25.00", date(2026, 3, 5), "1234567890123 PP.1234.PP"))
    t = admin.get("/api/transactions").json()["items"][0]
    assert t["linked_merchant"] == "REWE Markt GmbH"
    assert looks_like_supermarket(t, supermarket)


def test_manual_assignments_survive_the_import(admin, rewe_account, merchant):
    other = find_category(admin, "Sonstiges", "Unkategorisiert")
    store(rewe_account, pp_tx("-25.00", date(2026, 3, 5), "1234567890123 PP.1234.PP"))
    t = admin.get("/api/transactions").json()["items"][0]
    assert admin.patch(f"/api/transactions/{t['id']}", json={"category_id": other}).status_code == 200
    upload(admin, merchant, rewe_report())
    after = admin.get(f"/api/transactions/{t['id']}").json()
    assert after["category_id"] == other and after["category_source"] == "manual"
    assert after["linked_merchant"] == "REWE Markt GmbH"


def test_rule_assignments_survive_the_import(admin, rewe_account, merchant):
    other = find_category(admin, "Sonstiges", "Unkategorisiert")
    assert admin.post("/api/rules", json={"category_id": other, "pattern": "PayPal"}).status_code == 201
    store(rewe_account, pp_tx("-25.00", date(2026, 3, 5), "1234567890123 PP.1234.PP"))
    assert admin.get("/api/transactions").json()["items"][0]["category_source"] == "rule"
    upload(admin, merchant, rewe_report())
    after = admin.get("/api/transactions").json()["items"][0]
    assert after["category_id"] == other and after["category_source"] == "rule"
    assert after["linked_merchant"] == "REWE Markt GmbH"


def test_confirming_a_suggestion_recategorizes_that_transaction(admin, rewe_account, merchant):
    supermarket = find_category(admin, "Lebensmittel", "Supermarkt")
    store(rewe_account, pp_tx("-25.00", date(2026, 3, 5), "Lastschrift"))
    upload(admin, merchant, rewe_report())
    t = admin.get("/api/transactions").json()["items"][0]
    assert t["order_link"] == "suggested" and not looks_like_supermarket(t, supermarket)
    (link,) = orders_of(admin, t["id"])
    admin.post(f"/api/order-links/{link['link_id']}/confirm")
    after = admin.get(f"/api/transactions/{t['id']}").json()
    assert looks_like_supermarket(after, supermarket)


# --- Migration ------------------------------------------------------------


def test_migration_0013_adds_and_removes_the_columns():
    url = make_url(str(engine.url.render_as_string(hide_password=False)))
    name = "budgie_migration_test"
    admin_engine = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        conn.execute(text(f"DROP DATABASE IF EXISTS {name}"))
        conn.execute(text(f"CREATE DATABASE {name}"))
    target = url.set(database=name)
    # alembic.ini cannot take the percent-encoded form of a socket path, so build the string from the original
    env = {**os.environ, "BUDGIE_DATABASE_URL": get_settings().database_url.replace(f"/{url.database}", f"/{name}", 1)}
    backend = Path(__file__).parent.parent

    def alembic(*args: str) -> None:
        run = subprocess.run(  # noqa: S603
            [sys.executable, "-m", "alembic", *args], cwd=backend, env=env, capture_output=True, text=True
        )
        assert run.returncode == 0, run.stderr

    def columns() -> set[str]:
        eng = create_engine(target)
        try:
            return {c["name"] for c in inspect(eng).get_columns("merchant_orders")}
        finally:
            eng.dispose()

    try:
        alembic("upgrade", "0012")
        assert not {"counterparty", "bank_reference"} & columns()
        alembic("upgrade", "head")
        assert {"counterparty", "bank_reference"} <= columns()
        alembic("downgrade", "0012")
        assert not {"counterparty", "bank_reference"} & columns()
    finally:
        with admin_engine.connect() as conn:
            conn.execute(text(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)"))
        admin_engine.dispose()
