"""The yearly overview: categories by month."""

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.main import app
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


@pytest.fixture
def food(admin) -> int:
    return find_category(admin, "Lebensmittel")


@pytest.fixture
def market(admin) -> int:
    return find_category(admin, "Lebensmittel", "Supermarkt")


@pytest.fixture
def drinks(admin) -> int:
    return find_category(admin, "Lebensmittel", "Getränke")


@pytest.fixture
def salary(admin) -> int:
    return find_category(admin, "Einnahmen", "Gehalt")


def report(client, year: int | None = 2026, **params) -> dict:
    if year is not None:
        params["year"] = year
    r = client.get("/api/reports/year", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def row(rows: list[dict], category_id: int | None) -> dict:
    return next(r for r in rows if r["category_id"] == category_id)


def filled(data: dict, amounts: list[str | None]) -> dict[int, str]:
    """The months (1 to 12) with an amount other than zero."""
    assert len(amounts) == len(data["months"]) == 12
    return {i + 1: a for i, a in enumerate(amounts) if a is not None and a != "0.00"}


def known(amounts: list[str | None]) -> list[int]:
    """The months (1 to 12) that have data."""
    return [i + 1 for i, a in enumerate(amounts) if a is not None]


def split(client, payee: str, *shares: tuple[int, str]) -> None:
    found = client.get("/api/transactions", params={"q": payee}).json()["items"][0]
    body = {"splits": [{"category_id": c, "amount": a} for c, a in shares]}
    r = client.put(f"/api/transactions/{found['id']}/splits", json=body)
    assert r.status_code == 200, r.text


def test_empty(admin):
    data = report(admin, None)
    assert data["year"] == 2026
    assert [m["month"] for m in data["months"]] == [f"2026-{m:02d}" for m in range(1, 13)]
    assert [m["running"] for m in data["months"]] == [False] * 10 + [True, False]
    assert (data["has_data"], data["compared"]) == (False, None)
    assert data["income_categories"] == data["expense_categories"] == []
    for key in ("income", "expenses", "net"):
        assert data[key]["amounts"] == [None] * 12
        assert (data[key]["total"], data[key]["average"], data[key]["previous_total"]) == ("0.00", None, None)
        assert (data[key]["compared_current"], data[key]["compared_previous"]) == (None, None)


def test_main_with_direct_bookings_shares_and_refunds(admin, account, food, market, drinks):
    categorize(admin, account, market, on("REWE", "-100.00", 2026, 9), on("REWE Gutschrift", "15.00", 2026, 9))
    categorize(admin, account, food, on("Wochenmarkt", "-5.00", 2026, 9))
    categorize(admin, account, market, on("Retoure", "8.00", 2026, 10))
    store(account, on("Kaufland", "-30.00", 2026, 9))
    housing = find_category(admin, "Wohnen")
    split(admin, "Kaufland", (drinks, "-12.00"), (housing, "-18.00"))

    data = report(admin)
    main = row(data["expense_categories"], food)
    assert filled(data, main["amounts"]) == {9: "102.00", 10: "-8.00"}
    assert main["total"] == "94.00"
    assert [(c["category_id"], c["total"]) for c in main["children"]] == [(market, "77.00"), (drinks, "12.00")]
    assert row(data["expense_categories"], housing)["total"] == "18.00"
    assert data["expenses"]["total"] == "112.00"
    assert data["income"]["total"] == "0.00"
    assert data["net"]["total"] == "-112.00"


def test_transfers_are_left_out(admin, account):
    other = admin.post("/api/accounts", json={"name": "Tagesgeld", "iban": IBAN_B}).json()["id"]
    transfer = next(c for c in admin.get("/api/categories").json() if c["kind"] == "transfer")
    categorize(admin, account, transfer["id"], on("Sparen", "-100.00", 2026, 9))
    categorize(admin, other, transfer["id"], on("Eingang", "100.00", 2026, 9))
    data = report(admin)
    assert data["has_data"] is False
    assert data["income_categories"] == data["expense_categories"] == []
    assert data["net"]["total"] == "0.00"


def test_budget_month_over_the_turn_of_the_year(admin, account, salary):
    categorize(admin, account, salary, on("Firma", "3000.00", 2025, 12, day=28))
    this_year = report(admin)
    main = row(this_year["income_categories"], find_category(admin, "Einnahmen"))
    assert filled(this_year, main["amounts"]) == {1: "3000.00"}
    before = report(admin, 2025)
    assert before["has_data"] is False
    assert before["income_categories"] == []


def test_private_accounts_and_account_filter(admin, account, food, market):
    r = admin.post("/api/users", json={"username": "kim", "display_name": "Kim", "password": "geheim123"})
    assert r.status_code == 201, r.text
    kim = TestClient(app)
    assert kim.post("/api/auth/login", json={"username": "kim", "password": "geheim123"}).status_code == 200
    private = private_account(admin)
    categorize(admin, account, market, on("REWE", "-10.00", 2026, 10))
    categorize(admin, private, market, on("Geheim", "-60.00", 2026, 10), on("Geheim", "-1.00", 2025, 1))

    mine = report(admin)
    assert row(mine["expense_categories"], food)["total"] == "70.00"
    assert mine["expenses"]["previous_total"] == "1.00"

    theirs = report(kim)
    assert row(theirs["expense_categories"], food)["total"] == "10.00"
    # The private January 2025 does not count as the first month either
    assert theirs["expenses"]["previous_total"] is None
    assert known(theirs["expenses"]["amounts"]) == [10, 11]
    assert theirs["compared"] is None

    hidden = report(kim, account_id=private)
    assert (hidden["has_data"], hidden["expense_categories"]) == (False, [])

    only = report(admin, account_id=account)
    assert row(only["expense_categories"], food)["total"] == "10.00"
    assert only["expenses"]["previous_total"] is None


def test_comparison_running_year_and_future_months(admin, account, food, market, drinks):
    categorize(
        admin,
        account,
        market,
        on("REWE", "-40.00", 2025, 3),
        on("REWE", "-7.00", 2025, 12),
        on("REWE", "-100.00", 2026, 3),
        on("REWE", "-5.00", 2026, 10),
        on("REWE", "-500.00", 2026, 11),
    )
    categorize(admin, account, drinks, on("Getraenke", "-20.00", 2025, 5))

    data = report(admin)
    # Nothing before March 2025, the running month and the months to come are not compared
    assert data["compared"] == {"months": 8, "first": "2026-03", "last": "2026-10"}
    main = row(data["expense_categories"], food)
    assert (main["total"], main["previous_total"]) == ("605.00", "67.00")
    assert (main["compared_current"], main["compared_previous"]) == ("105.00", "60.00")
    # Only booked the year before: still a row
    child = row(main["children"], drinks)
    assert (child["total"], child["previous_total"]) == ("0.00", "20.00")
    assert (child["compared_current"], child["compared_previous"]) == ("0.00", "20.00")
    # December is still to come
    assert known(main["amounts"]) == list(range(1, 12))
    assert data["expenses"]["compared_current"] == "105.00"
    # January to October 2026
    assert data["expenses"]["average"] == "10.50"
    assert data["net"]["average"] == "-10.50"
    assert data["income"]["average"] == "0.00"


def test_booking_in_a_month_to_come(admin, account, market, salary):
    categorize(admin, account, market, on("REWE", "-40.00", 2026, 10))
    categorize(admin, account, salary, on("Firma", "3000.00", 2026, 11, day=28))
    data = report(admin)
    assert data["income"]["amounts"][11] == "3000.00"
    assert data["expenses"]["amounts"][11] == "0.00"
    # The row without a booking in December has no data there
    assert data["expense_categories"][0]["amounts"][11] is None


def test_full_past_year_and_first_data_in_mid_year(admin, account, food, market):
    categorize(
        admin,
        account,
        market,
        on("REWE", "-30.00", 2024, 7),
        on("REWE", "-60.00", 2025, 7),
        on("REWE", "-40.00", 2024, 12),
    )
    first = report(admin, 2024)
    assert known(first["expenses"]["amounts"]) == list(range(7, 13))
    assert first["expenses"]["average"] == "11.67"
    assert (first["compared"], first["expenses"]["previous_total"]) == (None, None)
    main = row(first["expense_categories"], food)
    assert (main["previous_total"], main["compared_current"]) == (None, None)

    half = report(admin, 2025)
    assert half["compared"] == {"months": 6, "first": "2025-07", "last": "2025-12"}
    assert (half["expenses"]["compared_current"], half["expenses"]["compared_previous"]) == ("60.00", "70.00")

    # With the month of the first data in January, a past year compares twelve months
    categorize(admin, account, market, on("REWE", "-1.00", 2023, 1))
    full = report(admin, 2025)
    assert full["compared"] == {"months": 12, "first": "2025-01", "last": "2025-12"}


def test_uncategorized_by_sign(admin, account):
    store(account, on("Unbekannt", "-70.00", 2026, 9), on("Jemand", "20.00", 2026, 9), on("Wer", "-5.00", 2026, 10))
    data = report(admin)
    spent = row(data["expense_categories"], None)
    assert (filled(data, spent["amounts"]), spent["total"]) == ({9: "70.00", 10: "5.00"}, "75.00")
    received = row(data["income_categories"], None)
    assert (filled(data, received["amounts"]), received["total"]) == ({9: "20.00"}, "20.00")
    assert spent["children"] == []
    assert data["net"]["total"] == "-55.00"


def delete_category(client, category_id: int) -> None:
    """The way to get shares without a category: the API does not accept new ones."""
    r = client.delete(f"/api/categories/{category_id}")
    assert r.status_code == 204, r.text


def month_view(client, month: str) -> dict:
    r = client.get("/api/overview", params={"month": month})
    assert r.status_code == 200, r.text
    return r.json()


def uncategorized(rows: list[dict]) -> tuple[str, int]:
    found = row(rows, None)
    return found["amount"], found["count"]


def test_month_view_counts_uncategorized_by_sign(admin, account):
    store(account, on("Jemand", "50.00", 2026, 9), on("Unbekannt", "-7.00", 2026, 9))
    data = month_view(admin, "2026-09")
    assert (data["income"], data["expenses"], data["net"]) == ("50.00", "7.00", "43.00")
    assert uncategorized(data["income_categories"]) == ("50.00", 1)
    assert uncategorized(data["expense_categories"]) == ("7.00", 1)
    assert data["uncategorized_count"] == 2


def test_month_view_counts_a_split_with_both_signs_once(admin, account, market, drinks):
    store(account, on("Kaufland", "-30.00", 2026, 9), on("Unbekannt", "-1.00", 2026, 9))
    # Two uncategorized shares per side, one share keeps its category
    shares = [(drinks, "-20.00"), (drinks, "-15.00"), (drinks, "8.00"), (drinks, "2.00"), (market, "-5.00")]
    split(admin, "Kaufland", *shares)
    delete_category(admin, drinks)
    data = month_view(admin, "2026-09")
    assert (data["income"], data["expenses"]) == ("10.00", "41.00")
    assert uncategorized(data["income_categories"]) == ("10.00", 1)
    assert uncategorized(data["expense_categories"]) == ("36.00", 2)
    assert data["uncategorized_count"] == 2


def test_equals_the_month_view(admin, account, food, market, drinks, salary):
    categorize(admin, account, salary, on("Firma", "3000.00", 2026, 4))
    categorize(admin, account, market, on("REWE", "-100.00", 2026, 3), on("REWE Gutschrift", "150.00", 2026, 4))
    categorize(admin, account, food, on("Wochenmarkt", "-5.00", 2026, 4))
    store(account, on("Unbekannt", "-7.00", 2026, 4), on("Jemand", "50.00", 2026, 4), on("Kaufland", "-30.00", 2026, 5))
    clothes = find_category(admin, "Shopping", "Kleidung")
    split(admin, "Kaufland", (clothes, "-40.00"), (drinks, "-12.00"), (clothes, "22.00"))
    delete_category(admin, clothes)

    year = report(admin)
    for month in ("2026-03", "2026-04", "2026-05"):
        data = month_view(admin, month)
        own = data["history"][-1]
        assert own["month"] == month
        assert (data["income"], data["expenses"]) == (own["income"], own["expenses"]), month
        i = int(month[-2:]) - 1
        assert (data["income"], data["expenses"]) == (year["income"]["amounts"][i], year["expenses"]["amounts"][i])


def test_equals_the_history_of_the_overview(admin, account, food, market, drinks, salary):
    categorize(admin, account, salary, on("Firma", "3000.00", 2025, 12, day=28), on("Firma", "3100.00", 2026, 9))
    categorize(admin, account, market, on("REWE", "-100.00", 2026, 3), on("REWE Gutschrift", "150.00", 2026, 4))
    categorize(admin, account, food, on("Wochenmarkt", "-5.00", 2026, 4))
    store(account, on("Unbekannt", "-7.00", 2026, 4), on("Jemand", "2.00", 2026, 4), on("Kaufland", "-30.00", 2026, 5))
    split(admin, "Kaufland", (drinks, "-12.00"), (market, "-18.00"))

    data = report(admin)
    r = admin.get("/api/overview", params={"month": "2026-12", "history_months": 12})
    assert r.status_code == 200, r.text
    history = r.json()["history"]
    assert [m["month"] for m in history] == [m["month"] for m in data["months"]]
    for i, month in enumerate(history):
        income, expenses = Decimal(month["income"]), Decimal(month["expenses"])
        # Months without data are null here and zero there
        assert Decimal(data["income"]["amounts"][i] or 0) == income, month["month"]
        assert Decimal(data["expenses"]["amounts"][i] or 0) == expenses, month["month"]
        assert Decimal(data["net"]["amounts"][i] or 0) == income - expenses, month["month"]


def test_order(admin, account, food, market, drinks):
    housing = find_category(admin, "Wohnen")
    categorize(admin, account, market, on("REWE", "-10.00", 2026, 9))
    categorize(admin, account, drinks, on("Getraenke", "-20.00", 2026, 9))
    categorize(admin, account, housing, on("Miete", "-100.00", 2026, 9))
    store(account, on("Unbekannt", "-50.00", 2026, 9))
    data = report(admin)
    assert [c["category_id"] for c in data["expense_categories"]] == [housing, None, food]
    assert [c["category_id"] for c in row(data["expense_categories"], food)["children"]] == [drinks, market]


def test_invalid_year(admin):
    for year in (999, 1899, 9999, 20260):
        r = admin.get("/api/reports/year", params={"year": year})
        assert (r.status_code, r.json()["detail"]) == (400, "Ungültiges Jahr")
    assert admin.get("/api/reports/year", params={"year": "abc"}).status_code == 422


def test_signed_out(client):
    assert client.get("/api/reports/year").status_code == 401
