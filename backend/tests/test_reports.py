"""The history of a category."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.db import SessionLocal
from app.main import app
from app.models import Category, CategoryKind, Household
from app.routers import reports as reports_router

from .conftest import find_category
from .test_budgets import categorize, on, private_account, set_budget, set_yearly
from .test_transfers import IBAN_A, store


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


def report(client, category_id: int, month: str | None = "2026-11", **params) -> dict:
    if month is not None:
        params["month"] = month
    r = client.get(f"/api/reports/category/{category_id}", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def column(data: dict, key: str) -> dict[str, str]:
    """The months that have a value."""
    return {m["month"]: m[key] for m in data["months"] if m[key] is not None}


def split(client, payee: str, *shares: tuple[int, str]) -> None:
    found = client.get("/api/transactions", params={"q": payee}).json()["items"][0]
    body = {"splits": [{"category_id": c, "amount": a} for c, a in shares]}
    r = client.put(f"/api/transactions/{found['id']}/splits", json=body)
    assert r.status_code == 200, r.text


def test_empty(admin, food):
    data = report(admin, food, None)
    assert data["month"] == "2026-11"
    assert [m["month"] for m in data["months"]][::11] == ["2025-12", "2026-11"]
    assert len(data["months"]) == 12
    assert [m["running"] for m in data["months"]] == [False] * 11 + [True]
    assert column(data, "amount") == column(data, "previous") == column(data, "budget") == {}
    assert (data["average"], data["comparison"], data["count"]) == (None, None, 0)
    assert (data["payees"], data["payee_total"], data["budget_partial"]) == ([], "0.00", False)


def test_main_sub_splits_and_refunds(admin, account, food, market, drinks):
    categorize(admin, account, market, on("REWE", "-100.00", 2026, 9), on("REWE Gutschrift", "15.00", 2026, 9))
    categorize(admin, account, food, on("Wochenmarkt", "-5.00", 2026, 9))
    categorize(admin, account, market, on("Retoure", "8.00", 2026, 10))
    store(account, on("Kaufland", "-30.00", 2026, 9), on("Unbekannt", "-7.00", 2026, 9))
    other = find_category(admin, "Wohnen")
    split(admin, "Kaufland", (drinks, "-12.00"), (other, "-18.00"))

    data = report(admin, food)
    assert column(data, "amount") == {"2026-09": "102.00", "2026-10": "-8.00", "2026-11": "0.00"}
    assert data["count"] == 5
    assert column(report(admin, market), "amount")["2026-09"] == "85.00"
    assert column(report(admin, drinks), "amount")["2026-09"] == "12.00"


def test_income_and_budget_month(admin, account):
    salary = find_category(admin, "Einnahmen", "Gehalt")
    categorize(admin, account, salary, on("Firma", "3000.00", 2026, 9, day=28))
    data = report(admin, salary)
    assert column(data, "amount") == {"2026-10": "3000.00", "2026-11": "0.00"}
    assert column(data, "budget") == {}
    assert data["payees"] == [{"name": "Firma", "amount": "3000.00", "count": 1}]


def test_previous_year_average_and_running_month(admin, account, market):
    categorize(
        admin,
        account,
        market,
        on("REWE", "-40.00", 2025, 10),
        on("REWE", "-60.00", 2025, 12),
        on("REWE", "-100.00", 2026, 10),
        on("REWE", "-500.00", 2026, 11),
    )
    data = report(admin, market)
    # Nothing before October 2025: no data is not zero
    assert column(data, "previous") == {"2026-10": "40.00", "2026-11": "0.00"}
    assert column(data, "amount")["2025-12"] == "60.00"
    assert column(data, "amount")["2026-11"] == "500.00"
    # December 2025 to October 2026, without the running month
    assert data["average"] == "14.55"
    assert data["comparison"] == {"current": "100.00", "previous": "40.00", "months": 1}

    # A later month: November is still running, December has no data yet
    later = report(admin, market, "2027-01")
    assert [m["amount"] for m in later["months"][-3:]] == ["500.00", None, None]
    assert later["months"][-1]["previous"] == "0.00"
    assert later["months"][-2]["previous"] == "60.00"
    # February to October 2026: the running month and the months to come do not count
    assert later["average"] == "11.11"
    assert later["comparison"] == {"current": "100.00", "previous": "40.00", "months": 1}

    earlier = report(admin, market, "2025-10")
    assert column(earlier, "amount") == {"2025-10": "40.00"}
    assert (earlier["average"], earlier["comparison"]) == ("40.00", None)
    assert column(report(admin, market, "2025-09"), "amount") == {}


def test_budget_follows_changes(admin, account, food, market):
    set_budget(admin, food, "100", "2026-03", carry_over=True)
    set_budget(admin, food, "150", "2026-06")
    set_yearly(admin, food, "900", "2026-08")
    set_budget(admin, food, "200", "2026-09")
    set_budget(admin, food, None, "2026-11")
    data = report(admin, food, "2026-11")
    assert column(data, "budget") == {
        "2026-03": "100.00",
        "2026-04": "100.00",
        "2026-05": "100.00",
        "2026-06": "150.00",
        "2026-07": "150.00",
        "2026-09": "200.00",
        "2026-10": "200.00",
    }
    assert data["budget_partial"] is False
    assert column(report(admin, food, account_id=account), "budget") == {}
    assert column(report(admin, market), "budget") == {}


def test_flag_for_yearly_subcategory(admin, account, food, market, drinks):
    set_budget(admin, food, "100", "2026-09")
    set_yearly(admin, drinks, "300", "2026-09")
    categorize(admin, account, drinks, on("Getraenke", "-20.00", 2026, 8))
    categorize(admin, account, market, on("REWE", "-20.00", 2026, 9))
    # No budget line in August
    assert report(admin, food)["budget_partial"] is False
    categorize(admin, account, drinks, on("Getraenke", "-20.00", 2026, 9))
    assert report(admin, food)["budget_partial"] is True
    assert report(admin, food, account_id=account)["budget_partial"] is False


def test_private_accounts_and_account_filter(admin, account, food, market):
    r = admin.post("/api/users", json={"username": "kim", "display_name": "Kim", "password": "geheim123"})
    assert r.status_code == 201, r.text
    kim = TestClient(app)
    assert kim.post("/api/auth/login", json={"username": "kim", "password": "geheim123"}).status_code == 200
    private = private_account(admin)
    set_budget(admin, market, "100", "2026-09")
    categorize(admin, account, market, on("REWE", "-10.00", 2026, 10))
    categorize(admin, private, market, on("Geheim", "-60.00", 2026, 10), on("Geheim", "-1.00", 2026, 1))

    mine = report(admin, market)
    assert column(mine, "amount")["2026-10"] == "70.00"
    assert mine["budget_partial"] is True
    assert [p["name"] for p in mine["payees"]] == ["Geheim", "REWE"]

    theirs = report(kim, market)
    # The private January does not count as the first month either
    assert column(theirs, "amount") == {"2026-10": "10.00", "2026-11": "0.00"}
    assert theirs["budget_partial"] is False
    assert [p["name"] for p in theirs["payees"]] == ["REWE"]
    assert column(theirs, "budget") == {"2026-09": "100.00", "2026-10": "100.00", "2026-11": "100.00"}
    # Like the overview: an account the user cannot see has nothing
    hidden = report(kim, market, account_id=private)
    assert column(hidden, "amount") == column(hidden, "previous") == {}
    assert (hidden["payees"], hidden["count"]) == ([], 0)

    only = report(admin, market, account_id=account)
    assert column(only, "amount") == {"2026-10": "10.00", "2026-11": "0.00"}
    assert [p["name"] for p in only["payees"]] == ["REWE"]


def test_payees(admin, account, food, market, drinks):
    categorize(
        admin,
        account,
        market,
        on("REWE", "-10.00", 2026, 10),
        on("Rewe ", "-20.00", 2026, 9),
        on("REWE", "-5.00", 2025, 12),
        on("Aldi", "-9.00", 2026, 10),
        on("Edeka", "-8.00", 2026, 10),
        on("Lidl", "-7.00", 2026, 10),
        on("Netto", "-6.00", 2026, 10),
        on("Penny", "-1.00", 2026, 10),
        on("Gutschrift", "4.00", 2026, 10),
        on("", "-50.00", 2026, 10),
        on("REWE", "-999.00", 2025, 11),
    )
    store(account, on("Kaufland", "-30.00", 2026, 10))
    split(admin, "Kaufland", (drinks, "-12.00"), (market, "-18.00"))

    data = report(admin, food)
    assert data["payees"] == [
        {"name": "", "amount": "50.00", "count": 1},
        {"name": "REWE", "amount": "35.00", "count": 3},
        # Both shares of the split count for the main category, once as a transaction
        {"name": "Kaufland", "amount": "30.00", "count": 1},
        {"name": "Aldi", "amount": "9.00", "count": 1},
        {"name": "Edeka", "amount": "8.00", "count": 1},
    ]
    assert data["payee_total"] == "146.00"
    assert report(admin, drinks)["payees"] == [{"name": "Kaufland", "amount": "12.00", "count": 1}]


def test_invalid(admin, food):
    transfer = next(c for c in admin.get("/api/categories").json() if c["kind"] == "transfer")
    for category_id in (transfer["id"], transfer["children"][0]["id"]):
        r = admin.get(f"/api/reports/category/{category_id}")
        assert (r.status_code, r.json()["detail"]) == (400, "Für Umbuchungskategorien gibt es keine Auswertung")
    assert admin.get(f"/api/reports/category/{food}", params={"month": "2026-13"}).status_code == 400
    assert admin.get("/api/reports/category/999999").status_code == 404
    with SessionLocal() as db:
        household = Household(name="Andere Familie")
        db.add(household)
        db.flush()
        category = Category(household_id=household.id, name="Fremd", kind=CategoryKind.expense)
        db.add(category)
        db.commit()
        foreign = category.id
    assert admin.get(f"/api/reports/category/{foreign}").status_code == 404


def test_signed_out(client):
    assert client.get("/api/reports/category/1").status_code == 401
