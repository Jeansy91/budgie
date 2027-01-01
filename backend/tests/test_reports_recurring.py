"""The report "fixed costs": endpoint, visibility and hiding."""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db import SessionLocal
from app.main import app
from app.models import HiddenRecurring, Transaction
from app.routers import reports as reports_router

from .conftest import find_category
from .test_budgets import categorize, on, private_account
from .test_transfers import IBAN_A, IBAN_B, store


@pytest.fixture(autouse=True)
def today(monkeypatch):
    """The running month is November 2026."""
    monkeypatch.setattr(reports_router, "current_day", lambda: date(2026, 11, 15))


@pytest.fixture
def account(admin, no_ai) -> int:
    return admin.post("/api/accounts", json={"name": "Giro", "iban": IBAN_A}).json()["id"]


def months(payee: str, amount: str, first: int = 6, last: int = 11, day: int = 3):
    return [on(payee, amount, 2026, m, day=day) for m in range(first, last + 1)]


def report(client, **params) -> dict:
    r = client.get("/api/reports/recurring", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def names(data: dict) -> list[str]:
    return [i["name"] for i in data["items"]]


def hide(client, transaction_id: int, hidden: bool = True):
    return client.put(f"/api/reports/recurring/{transaction_id}/hidden", json={"hidden": hidden})


def transaction_ids(payee: str) -> list[int]:
    with SessionLocal() as db:
        return list(
            db.scalars(select(Transaction.id).where(Transaction.payee == payee).order_by(Transaction.booking_date))
        )


def hidden_count() -> int:
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(HiddenRecurring)) or 0


def second_user(admin) -> TestClient:
    r = admin.post("/api/users", json={"username": "kim", "display_name": "Kim", "password": "geheim123"})
    assert r.status_code == 201, r.text
    kim = TestClient(app)
    assert kim.post("/api/auth/login", json={"username": "kim", "password": "geheim123"}).status_code == 200
    return kim


def test_empty(admin):
    data = report(admin)
    assert (data["month"], data["reference"]) == ("2026-11", "2026-11-15")
    assert data["items"] == []
    assert (data["total_per_month"], data["income_average"], data["price_rises"]) == ("0.00", None, 0)


def test_series_with_category_name_order_and_total(admin, account):
    insurance = find_category(admin, "Wohnen")
    categorize(
        admin,
        account,
        insurance,
        on("Muster Versicherung", "-120.00", 2025, 10),
        on("Muster Versicherung", "-120.00", 2026, 10),
    )
    store(account, *months("Stream Beispiel", "-9.99", last=8), *months("Stream Beispiel", "-11.99", first=9))
    latest = transaction_ids("Stream Beispiel")[-1]
    r = admin.patch(f"/api/transactions/{latest}", json={"custom_name": "Filme"})
    assert r.status_code == 200, r.text

    data = report(admin)
    assert names(data) == ["Filme", "Muster Versicherung"]
    stream, yearly = data["items"]
    assert stream == {
        "transaction_id": latest,
        "name": "Filme",
        "search": "Stream Beispiel",
        "category_id": None,
        "category_name": None,
        "main_category_id": None,
        "rhythm": "monthly",
        "amount": "11.99",
        "monthly_amount": "11.99",
        "last_date": "2026-11-03",
        "count": 6,
        "account_id": account,
        "price_change": {"before": "9.99", "now": "11.99", "since": "2026-09-03"},
        "hidden": False,
    }
    assert (yearly["rhythm"], yearly["amount"], yearly["monthly_amount"]) == ("yearly", "120.00", "10.00")
    assert (yearly["category_id"], yearly["main_category_id"], yearly["category_name"]) == (
        insurance,
        insurance,
        "Wohnen",
    )
    assert (data["total_per_month"], data["price_rises"]) == ("21.99", 1)


def test_subcategory_has_the_colour_of_its_main_category(admin, account):
    food, drinks = find_category(admin, "Lebensmittel"), find_category(admin, "Lebensmittel", "Getränke")
    categorize(admin, account, drinks, *months("Muster Getränke", "-20.00"))
    (item,) = report(admin)["items"]
    assert (item["category_id"], item["main_category_id"], item["category_name"]) == (drinks, food, "Getränke")


def test_split_transaction_counts_once_with_its_full_amount(admin, account):
    store(account, *months("Muster Bank", "-100.00"))
    latest = transaction_ids("Muster Bank")[-1]
    housing, food = find_category(admin, "Wohnen"), find_category(admin, "Lebensmittel")
    shares = [{"category_id": food, "amount": "-30.00"}, {"category_id": housing, "amount": "-70.00"}]
    r = admin.put(f"/api/transactions/{latest}/splits", json={"splits": shares})
    assert r.status_code == 200, r.text
    (item,) = report(admin)["items"]
    assert (item["amount"], item["count"], item["category_id"]) == ("100.00", 6, housing)


def test_transfers_and_income_are_no_fixed_costs(admin, account):
    transfer = next(c for c in admin.get("/api/categories").json() if c["kind"] == "transfer")
    categorize(admin, account, transfer["id"], *months("Sparen", "-100.00"))
    store(account, *months("Firma", "3000.00"))
    assert report(admin)["items"] == []


def test_reference_is_the_end_of_the_month_at_most_today(admin, account):
    store(account, *months("Beispiel Abo", "-5.00", first=1, last=5), *months("Anderer Verein", "-6.00", day=1))
    assert names(report(admin)) == ["Anderer Verein"]
    may = report(admin, month="2026-05")
    assert (may["reference"], names(may)) == ("2026-05-31", ["Beispiel Abo"])
    # Two payments by the end of July for the second one
    assert names(report(admin, month="2026-07")) == []
    assert report(admin, month="2027-03")["reference"] == "2026-11-15"


def test_bad_month(admin):
    assert admin.get("/api/reports/recurring", params={"month": "2026-13"}).status_code == 400


def test_account_a_few_weeks_behind_keeps_its_payments(admin, account):
    other = admin.post("/api/accounts", json={"name": "Zweit", "iban": IBAN_B}).json()["id"]
    # Fetched last five weeks ago: by today the November payment would be overdue
    store(account, *months("Beispiel Abo", "-5.00", last=10, day=1), on("Einmal", "-1.00", 2026, 10, day=11))
    store(other, *months("Anderer Verein", "-6.00", day=1))
    assert sorted(names(report(admin))) == ["Anderer Verein", "Beispiel Abo"]


def test_abandoned_account_loses_its_payments(admin, account):
    # Nothing for six months
    store(account, *months("Beispiel Abo", "-5.00", first=1, last=5))
    assert report(admin)["items"] == []


def test_cash_account_is_left_out(admin, account):
    entry = {"amount": "-3.00", "payee": "Beispiel Kiosk"}
    for month in range(6, 12):
        response = admin.post("/api/transactions", json={**entry, "booking_date": f"2026-{month:02d}-03"})
        assert response.status_code == 201, response.text
        cash = response.json()["account_id"]
    # Entries by hand on another account count
    for month in range(6, 12):
        response = admin.post(
            "/api/transactions",
            json={
                "amount": "-4.00",
                "payee": "Beispiel Verein",
                "booking_date": f"2026-{month:02d}-03",
                "account_id": account,
            },
        )
        assert response.status_code == 201, response.text
    assert names(report(admin)) == ["Beispiel Verein"]
    assert report(admin, account_id=cash)["items"] == []


def test_private_accounts_and_account_filter(admin, account):
    kim = second_user(admin)
    private = private_account(admin)
    store(account, *months("Beispiel Abo", "-5.00"))
    store(private, *months("Geheim", "-60.00"))

    assert names(report(admin)) == ["Geheim", "Beispiel Abo"]
    assert names(report(kim)) == ["Beispiel Abo"]
    assert report(kim)["total_per_month"] == "5.00"
    assert names(report(admin, account_id=private)) == ["Geheim"]
    assert names(report(admin, account_id=account)) == ["Beispiel Abo"]
    assert names(report(kim, account_id=private)) == []


def test_hiding_needs_a_visible_transaction(admin, account):
    kim = second_user(admin)
    private = private_account(admin)
    store(private, *months("Geheim", "-60.00"))
    secret = transaction_ids("Geheim")[-1]

    assert hide(kim, secret).status_code == 404
    assert hide(kim, secret, False).status_code == 404
    assert hide(admin, 999999).status_code == 404
    assert hide(TestClient(app), secret).status_code == 401
    assert hidden_count() == 0


def test_hiding_applies_to_the_household_and_survives_new_payments(admin, account):
    kim = second_user(admin)
    store(account, *months("Stream Beispiel", "-9.99", last=8), *months("Beispiel Abo", "-5.00", last=8))
    august = transaction_ids("Stream Beispiel")[-1]
    response = hide(admin, august)
    assert response.status_code == 204, response.text
    response = hide(admin, august)  # hiding twice changes nothing
    assert response.status_code == 204
    assert hidden_count() == 1

    # A new price and a new spelling
    store(account, *months("STREAM BEISPIEL 12345678", "-11.99", first=9), *months("Beispiel Abo", "-5.00", first=9))
    data = report(kim)
    assert [(i["search"], i["hidden"]) for i in data["items"]] == [("STREAM BEISPIEL", True), ("Beispiel Abo", False)]
    assert (data["total_per_month"], data["price_rises"]) == ("5.00", 0)

    # Showing it through another payment of the series removes the entry
    response = hide(kim, data["items"][0]["transaction_id"], False)
    assert response.status_code == 204, response.text
    assert hidden_count() == 0
    assert [i["hidden"] for i in report(admin)["items"]] == [False, False]


def test_showing_leaves_other_series_hidden(admin, account):
    store(account, *months("Muster Versicherung", "-12.50", day=1), *months("Muster Versicherung", "-48.00", day=1))
    first, second = report(admin)["items"]
    for item in (first, second):
        response = hide(admin, item["transaction_id"])
        assert response.status_code == 204, response.text
    response = hide(admin, first["transaction_id"], False)
    assert response.status_code == 204, response.text
    assert [i["hidden"] for i in report(admin)["items"]] == [False, True]


def test_deleting_the_transaction_removes_the_entry(admin, account):
    store(account, *months("Beispiel Abo", "-5.00"))
    latest = transaction_ids("Beispiel Abo")[-1]
    response = hide(admin, latest)
    assert response.status_code == 204, response.text
    with SessionLocal() as db:
        db.delete(db.get(Transaction, latest))
        db.commit()
    assert hidden_count() == 0


def test_income_average(admin, account):
    # Nothing before March; the running November does not count
    store(
        account,
        on("Firma", "3000.00", 2026, 3),
        on("Firma", "3000.00", 2026, 4),
        on("Firma", "9999.00", 2026, 11),
        *months("Beispiel Abo", "-5.00"),
    )
    # March to October: 6000 in eight months
    assert report(admin)["income_average"] == "750.00"
    # Up to April: two months
    assert report(admin, month="2026-04")["income_average"] == "3000.00"


def test_no_income(admin, account):
    store(account, *months("Beispiel Abo", "-5.00"))
    assert report(admin)["income_average"] is None


def test_number_of_queries_does_not_grow(admin, account):
    from sqlalchemy import event

    from app.db import engine

    def queries() -> int:
        statements: list[str] = []

        def record(conn, cursor, statement, parameters, context, executemany):
            statements.append(statement)

        event.listen(engine, "before_cursor_execute", record)
        try:
            report(admin)
        finally:
            event.remove(engine, "before_cursor_execute", record)
        return len(statements)

    store(account, *months("Eins", "-1.00"))
    one = queries()
    store(account, *[row for n in range(20) for row in months(f"Verein {n}", "-2.00")])
    assert queries() == one
