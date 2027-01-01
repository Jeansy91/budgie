"""Monthly and yearly budgets per category."""

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import reports
from app.db import SessionLocal
from app.importers.ing_csv import ParsedTransaction
from app.main import app
from app.models import Budget, Category, CategoryKind, Household, Transaction

from .conftest import find_category
from .test_categories import assign, create, merge, move
from .test_transfers import IBAN_A, IBAN_B, parsed, store


def on(payee: str, amount: str, year: int, month: int, day: int = 5) -> ParsedTransaction:
    """A transaction in another month than the November 2026 of `parsed`."""
    row = parsed(payee, amount, None, day=day, purpose=f"{year}-{month}")
    row.booking_date = date(year, month, day)
    return row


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


def put(client, category_id: int, amount: str | None, month: str = "2026-11", carry_over: bool = False, period="month"):
    body = {"month": month, "period": period, "amount": amount, "carry_over": carry_over}
    return client.put(f"/api/budgets/{category_id}", json=body)


def set_budget(
    client, category_id: int, amount: str | None, month: str = "2026-11", carry_over: bool = False, period="month"
) -> None:
    r = put(client, category_id, amount, month, carry_over, period)
    assert r.status_code == 204, r.text


def set_yearly(client, category_id: int, amount: str | None, month: str = "2026-11") -> None:
    set_budget(client, category_id, amount, month, period="year")


def report(client, month: str = "2026-11") -> dict:
    r = client.get("/api/budgets", params={"month": month})
    assert r.status_code == 200, r.text
    return r.json()


def rows(client, month: str = "2026-11") -> dict[int, dict]:
    return {b["category_id"]: b for b in report(client, month)["budgets"]}


def amounts(client, month: str) -> dict[int, str]:
    return {category_id: b["amount"] for category_id, b in rows(client, month).items()}


def history(category_id: int) -> list[tuple[str, str | None]]:
    with SessionLocal() as db:
        found = db.scalars(select(Budget).where(Budget.category_id == category_id).order_by(Budget.valid_from))
        return [(b.valid_from.isoformat()[:7], None if b.amount is None else str(b.amount)) for b in found]


def flags(category_id: int) -> list[tuple[str, str | None, bool]]:
    with SessionLocal() as db:
        found = db.scalars(select(Budget).where(Budget.category_id == category_id).order_by(Budget.valid_from))
        return [
            (b.valid_from.isoformat()[:7], None if b.amount is None else str(b.amount), b.carry_over) for b in found
        ]


def figures(client, category_id: int, month: str) -> tuple[str, str]:
    """What is carried into the month and what is available in it."""
    row = rows(client, month)[category_id]
    return row["carried"], row["available"]


def private_account(client) -> int:
    r = client.post("/api/accounts", json={"name": "Privat", "iban": IBAN_B, "shared": False})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def suggestion(client, category_id: int, month: str, period: str) -> str | None:
    r = client.get(f"/api/budgets/{category_id}/suggestion", params={"month": month, "period": period})
    assert r.status_code == 200, r.text
    return r.json()["amount"]


def average(client, category_id: int, month: str = "2026-12") -> str | None:
    return suggestion(client, category_id, month, "month")


def categorize(client, account_id: int, category_id: int, *transactions: ParsedTransaction) -> None:
    store(account_id, *transactions)
    for row in transactions:
        items = client.get("/api/transactions", params={"q": row.purpose, "limit": 100}).json()["items"]
        found = [t for t in items if t["payee"] == row.payee and t["booking_date"] == row.booking_date.isoformat()]
        assert len(found) == 1
        r = client.patch(f"/api/transactions/{found[0]['id']}", json={"category_id": category_id})
        assert r.status_code == 200, r.text


# --- Setting budgets -------------------------------------------------------


def test_history(admin, food):
    set_budget(admin, food, "500", "2026-03")
    set_budget(admin, food, "600", "2026-06")
    assert amounts(admin, "2026-02") == {}
    assert amounts(admin, "2026-03") == {food: "500.00"}
    assert amounts(admin, "2026-05") == {food: "500.00"}
    assert amounts(admin, "2027-05") == {food: "600.00"}

    # Ending keeps the earlier months
    set_budget(admin, food, None, "2026-09")
    assert amounts(admin, "2026-08") == {food: "600.00"}
    assert amounts(admin, "2026-09") == {}
    set_budget(admin, food, None, "2026-09")
    assert history(food) == [("2026-03", "500.00"), ("2026-06", "600.00"), ("2026-09", None)]

    # A change replaces the entry of the month and everything after it
    set_budget(admin, food, "550", "2026-06")
    assert history(food) == [("2026-03", "500.00"), ("2026-06", "550.00")]
    assert amounts(admin, "2026-12") == {food: "550.00"}


def test_invalid(admin, food):
    assert put(admin, food, "0").status_code == 422
    assert put(admin, food, "-5").status_code == 422
    assert put(admin, food, "1.234").status_code == 422
    assert put(admin, food, "10000000000").status_code == 422
    assert admin.put(f"/api/budgets/{food}", json={"month": "2026-11"}).status_code == 422
    assert admin.put(f"/api/budgets/{food}", json={"month": "2026-11", "amount": "10"}).status_code == 422
    assert admin.put(f"/api/budgets/{food}", json={"month": "2026-11", "carry_over": True}).status_code == 422
    without_period = {"month": "2026-11", "amount": "10", "carry_over": False}
    assert admin.put(f"/api/budgets/{food}", json=without_period).status_code == 422
    assert put(admin, food, "10", period="week").status_code == 422
    assert admin.get(f"/api/budgets/{food}/suggestion", params={"period": "week"}).status_code == 422
    assert put(admin, food, "10", "2026-13").status_code == 400
    assert admin.get("/api/budgets", params={"month": "x"}).status_code == 400
    assert admin.get("/api/budgets").status_code == 200
    r = put(admin, find_category(admin, "Einnahmen"), "10")
    assert (r.status_code, r.json()["detail"]) == (400, "Ein Budget gibt es nur für Ausgabenkategorien")
    salary = find_category(admin, "Einnahmen", "Gehalt")
    assert put(admin, salary, "10").status_code == 400
    assert admin.get(f"/api/budgets/{salary}/suggestion").status_code == 400


def test_foreign_household(admin):
    with SessionLocal() as db:
        household = Household(name="Andere Familie")
        db.add(household)
        db.flush()
        category = Category(household_id=household.id, name="Fremd", kind=CategoryKind.expense)
        db.add(category)
        db.flush()
        db.add(Budget(category_id=category.id, valid_from=date(2026, 1, 1), amount=10))
        db.commit()
        foreign = category.id
    assert put(admin, foreign, "5").status_code == 404
    assert put(admin, foreign, None).status_code == 404
    assert admin.get(f"/api/budgets/{foreign}/suggestion").status_code == 404
    assert report(admin)["budgets"] == []
    assert history(foreign) == [("2026-01", "10.00")]


def test_signed_out(client):
    assert client.get("/api/budgets").status_code == 401
    assert put(client, 1, "1").status_code == 401


# --- Spending --------------------------------------------------------------


def test_spending_and_totals(admin, account, food, market, drinks):
    housing = find_category(admin, "Wohnen")
    rent = admin.get("/api/categories").json()
    rent = next(c for c in rent if c["id"] == housing)["children"][0]["id"]
    categorize(admin, account, market, on("REWE", "-100.00", 2026, 11), on("REWE Gutschrift", "15.00", 2026, 11))
    categorize(admin, account, drinks, on("Getraenkemarkt", "-20.00", 2026, 11))
    categorize(admin, account, food, on("Wochenmarkt", "-5.00", 2026, 11))
    categorize(admin, account, rent, on("Vermieter", "-800.00", 2026, 11))
    categorize(admin, account, market, on("REWE Oktober", "-999.00", 2026, 10))
    categorize(admin, account, find_category(admin, "Einnahmen", "Gehalt"), on("Firma", "3000.00", 2026, 11))
    store(account, on("Unbekannt", "-7.00", 2026, 11))

    empty = report(admin)
    assert (empty["total_available"], empty["total_spent"]) == ("0.00", "0.00")
    assert (empty["unbudgeted"], empty["uncategorized"]) == ("917.00", "7.00")

    # Only subcategory budgets: they are added up
    set_budget(admin, market, "80")
    set_budget(admin, drinks, "30")
    data = report(admin)
    assert rows(admin)[market] == {
        "category_id": market,
        "name": "Supermarkt",
        "parent_id": food,
        "period": "month",
        "amount": "80.00",
        "carry_over": False,
        "carried": "0.00",
        "available": "80.00",
        "spent": "85.00",
        "private_spent": "0.00",
        "leaves_out_yearly": False,
    }
    assert (data["total_available"], data["total_spent"], data["unbudgeted"]) == ("110.00", "105.00", "812.00")

    # The main category covers all of them and counts once
    set_budget(admin, food, "100")
    data = report(admin)
    assert [b["category_id"] for b in data["budgets"]] == [food, market, drinks]
    assert rows(admin)[food]["spent"] == "110.00"
    assert (data["total_available"], data["total_spent"], data["unbudgeted"]) == ("100.00", "110.00", "807.00")
    assert data["uncategorized"] == "7.00"


def test_uncategorized_income_does_not_reduce_spending(admin, account, market):
    categorize(admin, account, market, on("REWE", "-100.00", 2026, 11))
    store(account, on("Unbekannt", "-7.00", 2026, 11), on("Jemand", "50.00", 2026, 11))
    data = report(admin)
    assert (data["unbudgeted"], data["uncategorized"]) == ("107.00", "7.00")
    set_budget(admin, market, "80")
    data = report(admin)
    assert (data["total_spent"], data["unbudgeted"], data["uncategorized"]) == ("100.00", "7.00", "7.00")


def test_splits_and_transfers(admin, account, market, drinks):
    set_budget(admin, market, "100")
    set_budget(admin, drinks, "50")
    store(account, on("Kaufland", "-30.00", 2026, 11), on("Tagesgeld", "-500.00", 2026, 11))
    items = {t["payee"]: t for t in admin.get("/api/transactions").json()["items"]}
    r = admin.put(
        f"/api/transactions/{items['Kaufland']['id']}/splits",
        json={"splits": [{"category_id": market, "amount": "-18.00"}, {"category_id": drinks, "amount": "-12.00"}]},
    )
    assert r.status_code == 200, r.text
    transfer = next(c for c in admin.get("/api/categories").json() if c["kind"] == "transfer")["children"][0]["id"]
    assign(admin, "Tagesgeld", transfer)
    assert (rows(admin)[market]["spent"], rows(admin)[drinks]["spent"]) == ("18.00", "12.00")
    data = report(admin)
    assert (data["unbudgeted"], data["uncategorized"]) == ("0.00", "0.00")


def test_private_accounts(admin, account, food, market):
    r = admin.post("/api/users", json={"username": "kim", "display_name": "Kim", "password": "geheim123"})
    assert r.status_code == 201, r.text
    kim = TestClient(app)
    assert kim.post("/api/auth/login", json={"username": "kim", "password": "geheim123"}).status_code == 200
    r = admin.post("/api/accounts", json={"name": "Privat", "iban": IBAN_B, "shared": False})
    assert r.status_code == 201, r.text
    private = r.json()["id"]
    set_budget(admin, market, "100")
    categorize(admin, account, market, on("REWE", "-40.00", 2026, 11))
    before = report(kim)
    averages = average(kim, market)
    categorize(
        admin,
        private,
        market,
        on("Delikatessen", "-25.00", 2026, 11),
        on("Frueher", "-600.00", 2026, 5),
    )
    store(private, on("Geheim", "-9.00", 2026, 11))

    own = report(admin)
    assert rows(admin)[market]["private_spent"] == "25.00"
    assert rows(admin)[market]["spent"] == "40.00"
    assert (own["total_spent"], own["unbudgeted"], own["uncategorized"]) == ("40.00", "0.00", "0.00")
    # The other user sees nothing of the private account, also not in the average
    assert report(kim) == before
    assert rows(kim)[market]["private_spent"] == "0.00"
    assert (average(kim, market), average(admin, market)) == (averages, averages)
    assert averages == "40.00"
    # Every user may change budgets
    set_budget(kim, food, "300")
    assert rows(admin)[food]["spent"] == "40.00"


def test_average(admin, account, market, drinks):
    assert average(admin, market) is None
    categorize(
        admin,
        account,
        market,
        on("Zu alt", "-999.00", 2026, 4),
        on("Juli", "-100.00", 2026, 7),
        on("November", "-50.00", 2026, 11),
    )
    # April to November would be eight months; June to November count
    assert average(admin, market) == "25.00"
    assert average(admin, drinks) == "0.00"
    # Nothing before the first transaction on a shared account
    assert average(admin, market, "2026-04") is None
    assert average(admin, market, "2026-06") == "499.50"


def test_average_rounds(admin, account, market):
    categorize(admin, account, market, on("September", "-100.00", 2026, 9))
    assert average(admin, market) == "33.33"


# --- Carry-over ------------------------------------------------------------


def test_carry_over_from_the_start_of_the_run(admin, account, market):
    categorize(
        admin,
        account,
        market,
        on("Juli", "-999.00", 2026, 7),
        on("August", "-40.00", 2026, 8),
        on("September", "-200.00", 2026, 9),
    )
    set_budget(admin, market, "100", "2026-06")
    set_budget(admin, market, "100", "2026-08", carry_over=True)
    # Before the run nothing is carried, and its first month starts at zero
    assert figures(admin, market, "2026-07") == ("0.00", "100.00")
    assert figures(admin, market, "2026-08") == ("0.00", "100.00")
    assert figures(admin, market, "2026-09") == ("60.00", "160.00")
    assert figures(admin, market, "2026-10") == ("-40.00", "60.00")
    assert figures(admin, market, "2026-11") == ("60.00", "160.00")
    # Future months carry the remainder on
    assert figures(admin, market, "2027-05") == ("660.00", "760.00")
    row = rows(admin, "2026-09")[market]
    assert (row["carry_over"], row["amount"], row["spent"]) == (True, "100.00", "200.00")
    assert report(admin, "2026-09")["total_available"] == "160.00"


def test_carry_over_more_than_the_amount(admin, account, market, drinks):
    categorize(admin, account, market, on("Oktober", "-100.00", 2026, 10))
    set_budget(admin, market, "10", "2026-10", carry_over=True)
    set_budget(admin, drinks, "20")
    assert figures(admin, market, "2026-11") == ("-90.00", "-80.00")
    data = report(admin)
    assert (data["total_available"], data["total_spent"]) == ("-60.00", "0.00")


def test_carry_over_amount_change(admin, account, market):
    categorize(admin, account, market, on("September", "-30.00", 2026, 9))
    set_budget(admin, market, "100", "2026-08", carry_over=True)
    set_budget(admin, market, "150", "2026-10", carry_over=True)
    assert figures(admin, market, "2026-10") == ("170.00", "320.00")
    assert figures(admin, market, "2026-11") == ("320.00", "470.00")
    # A change in the first month of the run keeps it the start
    set_budget(admin, market, "50", "2026-08", carry_over=True)
    assert figures(admin, market, "2026-10") == ("70.00", "120.00")


def test_carry_over_off_and_on_again(admin, market):
    set_budget(admin, market, "100", "2026-06", carry_over=True)
    set_budget(admin, market, "100", "2026-08")
    set_budget(admin, market, "100", "2026-10", carry_over=True)
    assert figures(admin, market, "2026-07") == ("100.00", "200.00")
    assert figures(admin, market, "2026-08") == ("0.00", "100.00")
    assert figures(admin, market, "2026-09") == ("0.00", "100.00")
    assert figures(admin, market, "2026-10") == ("0.00", "100.00")
    assert figures(admin, market, "2026-12") == ("200.00", "300.00")


def test_carry_over_removed_and_added_again(admin, market):
    set_budget(admin, market, "100", "2026-06", carry_over=True)
    # The switch means nothing for an entry that ends the budget
    set_budget(admin, market, None, "2026-08", carry_over=True)
    assert flags(market) == [("2026-06", "100.00", True), ("2026-08", None, False)]
    assert market not in rows(admin, "2026-08")
    set_budget(admin, market, "100", "2026-10", carry_over=True)
    assert figures(admin, market, "2026-10") == ("0.00", "100.00")
    assert figures(admin, market, "2026-11") == ("100.00", "200.00")


def test_carry_over_follows_recategorized_transactions(admin, account, market, drinks):
    set_budget(admin, market, "100", "2026-10", carry_over=True)
    categorize(admin, account, drinks, on("Markt", "-30.00", 2026, 10))
    assert figures(admin, market, "2026-11") == ("100.00", "200.00")
    found = admin.get("/api/transactions", params={"q": "2026-10"}).json()["items"]
    r = admin.patch(f"/api/transactions/{found[0]['id']}", json={"category_id": market})
    assert r.status_code == 200, r.text
    assert figures(admin, market, "2026-11") == ("70.00", "170.00")


def test_carry_over_main_and_sub_with_splits_and_refunds(admin, account, food, market, drinks):
    set_budget(admin, food, "200", "2026-10", carry_over=True)
    set_budget(admin, market, "100", "2026-10", carry_over=True)
    set_budget(admin, drinks, "50", "2026-10")
    categorize(admin, account, food, on("Wochenmarkt", "-5.00", 2026, 10))
    categorize(admin, account, market, on("Gutschrift", "15.00", 2026, 10))
    store(account, on("Kaufland", "-30.00", 2026, 10))
    split = admin.get("/api/transactions", params={"q": "Kaufland"}).json()["items"][0]
    r = admin.put(
        f"/api/transactions/{split['id']}/splits",
        json={"splits": [{"category_id": market, "amount": "-18.00"}, {"category_id": drinks, "amount": "-12.00"}]},
    )
    assert r.status_code == 200, r.text
    # The main category carries the spending of its subcategories, each budget on its own
    assert figures(admin, food, "2026-11") == ("180.00", "380.00")
    assert figures(admin, market, "2026-11") == ("97.00", "197.00")
    assert figures(admin, drinks, "2026-11") == ("0.00", "50.00")
    assert report(admin)["total_available"] == "380.00"


def test_carry_over_without_private_accounts(admin, account, market):
    set_budget(admin, market, "100", "2026-10", carry_over=True)
    categorize(admin, private_account(admin), market, on("Privat", "-60.00", 2026, 10))
    categorize(admin, account, market, on("REWE", "-10.00", 2026, 10))
    assert figures(admin, market, "2026-11") == ("90.00", "190.00")


def test_monthly_totals_match_the_month_report(admin, account, food, market, drinks):
    income = find_category(admin, "Einnahmen", "Gehalt")
    categorize(admin, account, market, on("REWE", "-100.00", 2026, 9), on("REWE Gutschrift", "15.00", 2026, 10))
    categorize(admin, account, drinks, on("Getraenke", "-20.00", 2026, 10))
    categorize(admin, account, food, on("Wochenmarkt", "-5.00", 2026, 11))
    categorize(admin, account, income, on("Firma", "3000.00", 2026, 10, day=28))
    store(account, on("Kaufland", "-30.00", 2026, 10), on("Unbekannt", "-7.00", 2026, 9))
    split = admin.get("/api/transactions", params={"q": "Kaufland"}).json()["items"][0]
    r = admin.put(
        f"/api/transactions/{split['id']}/splits",
        json={"splits": [{"category_id": market, "amount": "-18.00"}, {"category_id": drinks, "amount": "-12.00"}]},
    )
    assert r.status_code == 200, r.text

    with SessionLocal() as db:
        household_id = db.get(Category, food).household_id
        visible = [Transaction.account_id == account]
        totals = reports.totals_by_month(db, visible, date(2026, 9, 1), date(2027, 1, 1))
        for month in range(9, 13):
            start = date(2026, month, 1)
            end = date(2027, 1, 1) if month == 12 else date(2026, month + 1, 1)
            report_ = reports.month_report(db, visible, household_id, start, end)
            expected = {
                c.category_id: c.amount
                for main in report_.expense_categories
                if main.category_id is not None
                for c in (main, *main.children)
            }
            found: dict[int, Decimal] = {}
            for (spent_in, category_id), total in totals.items():
                if spent_in != start or category_id is None:
                    continue
                category = db.get(Category, category_id)
                if (category.parent or category).kind != CategoryKind.expense:
                    continue
                for covering in (category_id, category.parent_id):
                    if covering is not None:
                        found[covering] = found.get(covering, Decimal(0)) - total
            assert found == expected, month


def test_merge_carry_over(admin, market, drinks):
    set_budget(admin, market, "100", "2026-03")
    set_budget(admin, market, None, "2026-06")
    set_budget(admin, market, "100", "2026-09", carry_over=True)
    set_budget(admin, drinks, "50", "2026-01", carry_over=True)
    set_budget(admin, drinks, "50", "2026-11")
    assert merge(admin, drinks, market).status_code == 200
    # The switch of the target counts where it has a budget, else the one of the source
    assert flags(market) == [
        ("2026-01", "50.00", True),
        ("2026-03", "150.00", False),
        ("2026-06", "50.00", True),
        ("2026-09", "150.00", True),
        ("2026-11", "150.00", True),
    ]


def test_move_and_kind_change_keep_carry_over(admin, drinks):
    set_budget(admin, drinks, "30", "2026-10", carry_over=True)
    assert move(admin, drinks, find_category(admin, "Einnahmen")).status_code == 200
    assert move(admin, drinks, find_category(admin, "Freizeit")).status_code == 200
    assert flags(drinks) == [("2026-10", "30.00", True)]
    assert figures(admin, drinks, "2026-11") == ("30.00", "60.00")


# --- Changing categories ---------------------------------------------------


def test_kind_change_and_back(admin, account):
    main = create(admin, "Verein")
    sub = create(admin, "Beitrag", main)
    set_budget(admin, main, "40")
    set_budget(admin, sub, "20")
    assert admin.patch(f"/api/categories/{main}", json={"kind": "income"}).status_code == 200
    data = report(admin)
    assert (data["budgets"], data["total_available"]) == ([], "0.00")
    assert put(admin, sub, "30").status_code == 400
    assert admin.patch(f"/api/categories/{main}", json={"kind": "expense"}).status_code == 200
    assert amounts(admin, "2026-11") == {main: "40.00", sub: "20.00"}


def test_move(admin, food, drinks):
    set_budget(admin, drinks, "30")
    assert move(admin, drinks, find_category(admin, "Freizeit")).status_code == 200
    assert amounts(admin, "2026-11") == {drinks: "30.00"}
    assert move(admin, drinks, find_category(admin, "Einnahmen")).status_code == 200
    assert amounts(admin, "2026-11") == {}
    assert move(admin, drinks, food).status_code == 200
    assert amounts(admin, "2026-11") == {drinks: "30.00"}


def test_merge_subcategories(admin, market, drinks):
    set_budget(admin, market, "500", "2026-01")
    set_budget(admin, market, "550", "2026-06")
    set_budget(admin, market, None, "2026-10")
    set_budget(admin, drinks, "50", "2026-03")
    set_budget(admin, drinks, None, "2026-08")
    set_budget(admin, drinks, "60", "2026-10")
    assert merge(admin, drinks, market).status_code == 200
    assert history(market) == [
        ("2026-01", "500.00"),
        ("2026-03", "550.00"),
        ("2026-06", "600.00"),
        ("2026-08", "550.00"),
        ("2026-10", "60.00"),
    ]
    assert history(drinks) == []


def test_merge_ends_only_if_both_ended(admin, market, drinks):
    set_budget(admin, market, "10", "2026-01")
    set_budget(admin, market, None, "2026-05")
    set_budget(admin, drinks, None, "2026-05")
    assert merge(admin, drinks, market).status_code == 200
    assert history(market) == [("2026-01", "10.00"), ("2026-05", None)]


def test_merge_into_category_without_budget(admin, market, drinks):
    set_budget(admin, drinks, "50", "2026-03")
    assert merge(admin, drinks, market).status_code == 200
    assert history(market) == [("2026-03", "50.00")]


def test_merge_does_not_revive_ignored_budget(admin, market):
    main = create(admin, "Verein")
    sub = create(admin, "Beitrag", main)
    set_budget(admin, sub, "20")
    set_budget(admin, market, "100")
    assert admin.patch(f"/api/categories/{main}", json={"kind": "income"}).status_code == 200
    assert merge(admin, sub, market).status_code == 200
    assert history(market) == [("2026-11", "100.00")]


def test_merge_main_categories(admin, food, market, drinks):
    target = create(admin, "Essen")
    same = create(admin, "Supermarkt", target)
    set_budget(admin, food, "600")
    set_budget(admin, target, "100", "2026-05")
    set_budget(admin, market, "500")
    set_budget(admin, same, "70")
    set_budget(admin, drinks, "30")
    assert merge(admin, food, target).status_code == 200
    assert history(target) == [("2026-05", "100.00"), ("2026-11", "700.00")]
    assert history(same) == [("2026-11", "570.00")]
    assert amounts(admin, "2026-11") == {target: "700.00", same: "570.00", drinks: "30.00"}


def test_delete(admin, food, market):
    set_budget(admin, food, "600")
    set_budget(admin, market, "500")
    response = admin.delete(f"/api/categories/{food}")
    assert response.status_code == 204
    with SessionLocal() as db:
        assert db.scalars(select(Budget)).all() == []


# --- Yearly budgets --------------------------------------------------------


def totals(client, month: str = "2026-11") -> tuple[str, str, str]:
    data = report(client, month)
    return data["total_available"], data["total_spent"], data["unbudgeted"]


def periods(category_id: int) -> list[tuple[str, str, str | None, bool]]:
    with SessionLocal() as db:
        found = db.scalars(select(Budget).where(Budget.category_id == category_id).order_by(Budget.valid_from))
        return [
            (
                b.valid_from.isoformat()[:7],
                b.period.value,
                None if b.amount is None else str(b.amount),
                b.carry_over,
            )
            for b in found
        ]


def test_yearly_counts_since_january(admin, account, market):
    categorize(
        admin,
        account,
        market,
        on("Vorjahr", "-999.00", 2025, 12),
        on("Januar", "-100.00", 2026, 1),
        on("Juli", "-40.00", 2026, 7),
        on("Gutschrift", "15.00", 2026, 8),
        on("Dezember", "-7.00", 2026, 12),
        on("Neu", "-3.00", 2027, 1),
    )
    # Starting late in the year still counts from January
    set_yearly(admin, market, "600", "2026-07")
    assert market not in rows(admin, "2026-06")
    row = rows(admin, "2026-07")[market]
    assert (row["period"], row["amount"], row["available"], row["spent"]) == ("year", "600.00", "600.00", "140.00")
    assert (row["carried"], row["carry_over"]) == ("0.00", False)
    assert rows(admin, "2026-08")[market]["spent"] == "125.00"
    assert rows(admin, "2026-12")[market]["spent"] == "132.00"
    # A new year starts at zero
    assert rows(admin, "2027-01")[market]["spent"] == "3.00"
    assert rows(admin, "2028-01")[market]["spent"] == "0.00"
    # Yearly budgets are not part of the totals, but cover the spending of the month
    assert totals(admin, "2026-07") == ("0.00", "0.00", "0.00")


def test_yearly_has_no_carry_over(admin, market):
    set_budget(admin, market, "100", "2026-03", carry_over=True)
    set_budget(admin, market, "600", "2026-05", carry_over=True, period="year")
    set_budget(admin, market, "100", "2026-07", carry_over=True)
    assert periods(market) == [
        ("2026-03", "month", "100.00", True),
        ("2026-05", "year", "600.00", False),
        ("2026-07", "month", "100.00", True),
    ]
    # The yearly entry breaks the run
    assert figures(admin, market, "2026-07") == ("0.00", "100.00")
    assert figures(admin, market, "2026-09") == ("200.00", "300.00")
    assert figures(admin, market, "2026-04") == ("100.00", "200.00")


def test_switching_period_in_mid_year(admin, account, market):
    categorize(admin, account, market, on("Februar", "-50.00", 2026, 2), on("Juni", "-20.00", 2026, 6))
    set_budget(admin, market, "100", "2026-01")
    set_yearly(admin, market, "900", "2026-06")

    def seen(month: str) -> tuple[str, str, str]:
        row = rows(admin, month)[market]
        return row["period"], row["amount"], row["spent"]

    assert seen("2026-02") == ("month", "100.00", "50.00")
    assert seen("2026-06") == ("year", "900.00", "70.00")
    set_budget(admin, market, "80", "2026-09")
    assert seen("2026-02") == ("month", "100.00", "50.00")
    assert seen("2026-08") == ("year", "900.00", "70.00")
    assert seen("2026-09") == ("month", "80.00", "0.00")
    # Changing the period of an earlier month replaces the later entries
    set_budget(admin, market, "90", "2026-06")
    assert seen("2026-06") == ("month", "90.00", "20.00")
    assert [e[:2] for e in periods(market)] == [("2026-01", "month"), ("2026-06", "month")]
    set_yearly(admin, market, None, "2026-07")
    assert market not in rows(admin, "2026-07")


def test_yearly_subcategory_is_left_out_of_the_monthly_main_budget(admin, account, food, market, drinks):
    set_budget(admin, food, "300")
    set_budget(admin, drinks, "40")
    set_yearly(admin, market, "1200")
    row = rows(admin)[food]
    assert (row["spent"], row["leaves_out_yearly"]) == ("0.00", False)
    categorize(admin, account, food, on("Wochenmarkt", "-5.00", 2026, 11))
    categorize(admin, account, drinks, on("Getraenke", "-20.00", 2026, 11))
    categorize(admin, account, market, on("Jahresvorrat", "-700.00", 2026, 11), on("Januar", "-10.00", 2026, 1))
    categorize(admin, private_account(admin), market, on("Privat", "-8.00", 2026, 11))

    found = rows(admin)
    assert (found[food]["spent"], found[food]["private_spent"]) == ("25.00", "0.00")
    assert found[food]["leaves_out_yearly"] is True
    assert (found[market]["spent"], found[market]["private_spent"]) == ("710.00", "8.00")
    assert found[drinks]["leaves_out_yearly"] is False
    assert totals(admin) == ("300.00", "25.00", "0.00")
    # Earlier months, before the yearly budget, count the subcategory as before
    set_budget(admin, food, "300", "2026-01")
    set_yearly(admin, market, "1200")
    assert rows(admin, "2026-01")[food]["spent"] == "10.00"


def test_yearly_main_covers_all_subcategories(admin, account, food, market, drinks):
    set_yearly(admin, food, "5000")
    set_budget(admin, market, "100")
    set_yearly(admin, drinks, "200")
    categorize(admin, account, food, on("Wochenmarkt", "-5.00", 2026, 11))
    categorize(admin, account, market, on("REWE", "-60.00", 2026, 11), on("Januar", "-10.00", 2026, 1))
    categorize(admin, account, drinks, on("Getraenke", "-20.00", 2026, 3))
    found = rows(admin)
    assert (found[food]["spent"], found[food]["leaves_out_yearly"]) == ("95.00", False)
    assert (found[market]["spent"], found[drinks]["spent"]) == ("60.00", "20.00")
    # Monthly subcategory budgets are added up in the totals, the yearly main one is not
    assert totals(admin) == ("100.00", "60.00", "0.00")


def test_carry_over_leaves_out_months_with_a_yearly_subcategory(admin, account, food, market):
    categorize(
        admin,
        account,
        market,
        on("August", "-10.00", 2026, 8),
        on("September", "-500.00", 2026, 9),
        on("Oktober", "-600.00", 2026, 10),
        on("November", "-30.00", 2026, 11),
    )
    set_budget(admin, food, "100", "2026-08", carry_over=True)
    set_yearly(admin, market, "2000", "2026-09")
    set_budget(admin, market, "50", "2026-11")
    # August and November count, September and October had a yearly budget
    assert figures(admin, food, "2026-09") == ("90.00", "190.00")
    assert figures(admin, food, "2026-11") == ("290.00", "390.00")
    assert figures(admin, food, "2026-12") == ("360.00", "460.00")


def test_unbudgeted_with_mixed_budgets(admin, account, food, market, drinks):
    housing = find_category(admin, "Wohnen")
    leisure = find_category(admin, "Freizeit")
    categorize(admin, account, food, on("Wochenmarkt", "-1.00", 2026, 11))
    categorize(admin, account, market, on("REWE", "-2.00", 2026, 11))
    categorize(admin, account, drinks, on("Getraenke", "-4.00", 2026, 11))
    categorize(admin, account, housing, on("Vermieter", "-8.00", 2026, 11))
    categorize(admin, account, leisure, on("Kino", "-16.00", 2026, 11))
    store(account, on("Unbekannt", "-32.00", 2026, 11))
    assert totals(admin)[2] == "63.00"
    set_yearly(admin, market, "100")
    assert totals(admin)[2] == "61.00"
    set_budget(admin, drinks, "100")
    assert totals(admin)[2] == "57.00"
    set_yearly(admin, housing, "100")
    assert totals(admin)[2] == "49.00"
    # The main category covers everything below it, without counting anything twice
    set_budget(admin, food, "100")
    assert totals(admin) == ("100.00", "5.00", "48.00")
    set_yearly(admin, food, "100")
    assert totals(admin) == ("100.00", "4.00", "48.00")


def test_yearly_private_accounts(admin, account, market):
    private = private_account(admin)
    set_yearly(admin, market, "500")
    categorize(admin, account, market, on("REWE", "-40.00", 2026, 2))
    categorize(
        admin,
        private,
        market,
        on("Privat Maerz", "-25.00", 2026, 3),
        on("Privat Vorjahr", "-600.00", 2025, 11),
        on("Privat spaeter", "-9.00", 2026, 12),
    )
    row = rows(admin)[market]
    assert (row["spent"], row["private_spent"]) == ("40.00", "25.00")
    r = admin.post("/api/users", json={"username": "kim", "display_name": "Kim", "password": "geheim123"})
    assert r.status_code == 201, r.text
    kim = TestClient(app)
    assert kim.post("/api/auth/login", json={"username": "kim", "password": "geheim123"}).status_code == 200
    row = rows(kim)[market]
    assert (row["spent"], row["private_spent"]) == ("40.00", "0.00")


def test_merge_periods(admin, market, drinks):
    set_yearly(admin, market, "600", "2026-01")
    set_budget(admin, market, "10", "2026-05")
    set_budget(admin, market, None, "2026-07")
    set_budget(admin, drinks, "20", "2026-02", carry_over=True)
    set_yearly(admin, drinks, "100", "2026-09")
    assert merge(admin, drinks, market).status_code == 200
    assert periods(market) == [
        ("2026-01", "year", "600.00", False),
        # Different periods: the target applies unchanged
        ("2026-02", "year", "600.00", False),
        # Same period: added up, with the carry-over of the target
        ("2026-05", "month", "30.00", False),
        # Only one has a budget
        ("2026-07", "month", "20.00", True),
        ("2026-09", "year", "100.00", False),
    ]


def test_merge_yearly(admin, market, drinks):
    set_yearly(admin, market, "600")
    set_yearly(admin, drinks, "100")
    assert merge(admin, drinks, market).status_code == 200
    assert periods(market) == [("2026-11", "year", "700.00", False)]


def test_yearly_suggestion(admin, account, food, market, drinks):
    assert suggestion(admin, market, "2026-12", "year") is None
    categorize(
        admin,
        account,
        market,
        on("Zu alt", "-999.00", 2025, 11),
        on("Dezember", "-100.00", 2025, 12),
        on("November", "-50.00", 2026, 11),
        on("Laufend", "-77.00", 2026, 12),
    )
    categorize(admin, account, drinks, on("Getraenke", "-5.00", 2026, 6))
    assert suggestion(admin, market, "2026-12", "year") == "150.00"
    assert suggestion(admin, food, "2026-12", "year") == "155.00"
    # A yearly budget covers every subcategory, so none is left out of its suggestion
    set_yearly(admin, market, "600")
    assert suggestion(admin, food, "2026-12", "year") == "155.00"
    # Only full months before the current one count, also for a later month
    assert suggestion(admin, market, "2030-01", "year") == suggestion(admin, market, "2027-01", "year")


def test_yearly_suggestion_needs_twelve_months(admin, account, market):
    categorize(admin, account, market, on("Januar", "-120.00", 2026, 1))
    assert suggestion(admin, market, "2026-12", "year") is None
    categorize(admin, account, market, on("Dezember", "-30.00", 2025, 12))
    assert suggestion(admin, market, "2026-12", "year") == "150.00"


def test_average_leaves_out_yearly_subcategories(admin, account, food, market, drinks):
    categorize(admin, account, market, on("September", "-600.00", 2026, 9))
    categorize(admin, account, drinks, on("Getraenke", "-30.00", 2026, 9))
    assert average(admin, food) == "210.00"
    set_yearly(admin, market, "600", "2026-12")
    assert average(admin, food) == "10.00"
    # Not yearly yet in November (September and October average)
    assert average(admin, food, "2026-11") == "315.00"
    assert average(admin, market) == "200.00"
