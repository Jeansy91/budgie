"""Transactions recorded by hand, e.g. cash payments."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

from .conftest import find_category

IBAN = "DE89370400440532013000"  # the account of the sample CSV


def add(client, **overrides) -> dict:
    body = {"booking_date": "2026-11-14", "amount": "-2.50", "payee": "Coffee stand", **overrides}
    r = client.post("/api/transactions", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def account(client, name: str = "Checking", **extra) -> int:
    r = client.post("/api/accounts", json={"name": name, **extra})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def upload(client, content: bytes) -> dict:
    r = client.post("/api/imports/csv", files={"file": ("statement.csv", content, "text/csv")})
    assert r.status_code == 201, r.text
    return r.json()


def second_user(admin) -> TestClient:
    admin.post("/api/users", json={"username": "kim", "display_name": "Kim", "password": "geheim123"})
    other = TestClient(app)
    other.post("/api/auth/login", json={"username": "kim", "password": "geheim123"})
    return other


def items(client) -> list[dict]:
    return client.get("/api/transactions").json()["items"]


def test_create_with_explicit_account(admin, no_ai):
    acc = account(admin)
    t = add(admin, account_id=acc, payee="  Coffee stand  ", note="with a friend")
    assert t["account_id"] == acc
    assert t["is_manual"] is True
    assert (t["payee"], t["note"], t["amount"], t["currency"]) == ("Coffee stand", "with a friend", "-2.50", "EUR")
    assert (t["booking_date"], t["budget_date"]) == ("2026-11-14", "2026-11-14")
    assert (t["booking_text"], t["purpose"], t["category_id"]) == ("", "", None)
    detail = admin.get(f"/api/transactions/{t['id']}").json()
    assert detail["balance_after"] is None and detail["import_batch"] is None
    # No cash account is needed for this
    assert [a["is_cash"] for a in admin.get("/api/accounts").json()] == [False]


@pytest.mark.parametrize(("language", "name"), [("de", "Bargeld"), ("en", "Cash")])
def test_cash_account_is_created_once(admin, no_ai, language, name):
    admin.headers["Accept-Language"] = language
    first = add(admin)
    second = add(admin, account_id=None)
    assert first["account_id"] == second["account_id"]
    [cash] = admin.get("/api/accounts").json()
    assert cash["is_cash"] is True and cash["shared"] is True and cash["iban"] is None
    assert (cash["name"], cash["bank"], cash["transaction_count"]) == (name, name, 2)
    assert len(cash["member_ids"]) == 1


def test_private_cash_account_of_someone_else_is_not_used(admin, no_ai):
    mine = add(admin)["account_id"]
    admin.patch(f"/api/accounts/{mine}", json={"shared": False})
    other = second_user(admin)
    theirs = add(other)["account_id"]
    assert theirs != mine
    assert add(other)["account_id"] == theirs
    assert add(admin)["account_id"] == mine


def test_invisible_account_is_not_found(admin, no_ai):
    private = account(admin, shared=False)
    other = second_user(admin)
    body = {"booking_date": "2026-11-14", "amount": "-1", "payee": "Kiosk"}
    r = other.post("/api/transactions", json={**body, "account_id": private})
    assert r.status_code == 404

    own = add(other)
    r = other.patch(f"/api/transactions/{own['id']}", json={"account_id": private})
    assert r.status_code == 404
    assert items(other)[0]["account_id"] == own["account_id"]

    hidden = add(admin, account_id=private)
    r = other.patch(f"/api/transactions/{hidden['id']}", json={"amount": "-9"})
    assert r.status_code == 404
    r = other.delete(f"/api/transactions/{hidden['id']}")
    assert r.status_code == 404


@pytest.mark.parametrize(
    "bad",
    [
        {"amount": "0"},
        {"amount": "0.00"},
        {"amount": "-1.005"},
        {"amount": "10000000000"},
        {"amount": "NaN"},
        {"payee": "   "},
        {"payee": "x" * 256},
    ],
)
def test_invalid_input(admin, no_ai, bad):
    body = {"booking_date": "2026-11-14", "amount": "-2.50", "payee": "Kiosk"}
    r = admin.post("/api/transactions", json={**body, **bad})
    assert r.status_code == 422
    assert admin.get("/api/accounts").json() == []

    t = add(admin)
    r = admin.patch(f"/api/transactions/{t['id']}", json=bad)
    assert r.status_code == 422
    assert items(admin) == [t]


def test_largest_amount_fits(admin, no_ai):
    assert add(admin, amount="-9999999999.99")["amount"] == "-9999999999.99"


def test_given_category_wins_over_rules(admin):
    supermarket = find_category(admin, "Lebensmittel", "Supermarkt")
    rent = find_category(admin, "Wohnen", "Miete/Kredit")
    admin.post("/api/rules", json={"category_id": supermarket, "pattern": "Market"})

    given = add(admin, payee="Market", category_id=rent)
    assert (given["category_id"], given["category_source"]) == (rent, "manual")
    ruled = add(admin, payee="Market")
    assert (ruled["category_id"], ruled["category_source"]) == (supermarket, "rule")
    assert ruled["rule_id"] is not None


def test_unknown_category(admin, no_ai):
    body = {"booking_date": "2026-11-14", "amount": "-2.50", "payee": "Kiosk", "category_id": 999999}
    r = admin.post("/api/transactions", json=body)
    assert r.status_code == 404
    assert admin.get("/api/accounts").json() == []


def test_identical_entries_are_both_kept(admin, no_ai):
    assert add(admin)["id"] != add(admin)["id"]
    assert len(items(admin)) == 2


def test_edit_all_fields(admin, no_ai):
    salary = find_category(admin, "Einnahmen", "Gehalt")
    other_account = account(admin)
    t = add(admin)
    url = f"/api/transactions/{t['id']}"

    def patch(**body) -> dict:
        r = admin.patch(url, json=body)
        assert r.status_code == 200, r.text
        return r.json()["transaction"]

    out = patch(booking_date="2026-10-03", amount="-7.20", payee=" Bakery ", account_id=other_account, note="bread")
    assert (out["booking_date"], out["budget_date"]) == ("2026-10-03", "2026-10-03")
    assert (out["amount"], out["payee"], out["account_id"], out["note"]) == ("-7.20", "Bakery", other_account, "bread")
    assert out["category_id"] is None
    # Null fields stay as they are (except account_id, where null is the cash account)
    assert patch(booking_date=None, amount=None, payee=None) == out

    # An expense moving to another month, also at the end of a month
    assert patch(booking_date="2026-11-30")["budget_date"] == "2026-11-30"
    assert patch(booking_date="2026-09-15")["budget_date"] == "2026-09-15"

    # Salary at the end of a month counts towards the following one, through every edit
    assert patch(booking_date="2026-10-30", category_id=salary)["budget_date"] == "2026-10-30"
    assert patch(amount="3000")["budget_date"] == "2026-11-01"
    assert patch(booking_date="2026-11-30")["budget_date"] == "2026-12-01"
    assert patch(booking_date="2026-11-10")["budget_date"] == "2026-11-10"
    assert patch(booking_date="2026-11-30")["budget_date"] == "2026-12-01"
    assert patch(amount="-3000")["budget_date"] == "2026-11-30"


def test_imported_transactions_cannot_be_edited_or_deleted(admin, sample_csv, no_ai):
    upload(admin, sample_csv)
    imported = items(admin)[0]
    assert imported["is_manual"] is False
    url = f"/api/transactions/{imported['id']}"
    other_account = account(admin)
    for body in (
        {"booking_date": "2026-01-01"},
        {"amount": "-1.00"},
        {"payee": "Changed"},
        {"account_id": other_account},
    ):
        r = admin.patch(url, json={**body, "note": "must not be saved"}, headers={"Accept-Language": "en"})
        assert r.status_code == 400
        assert r.json()["detail"] == "Only manually entered transactions can be changed or deleted"
    r = admin.delete(url)
    assert r.status_code == 400
    assert items(admin)[0] == imported
    # Everything else can still be changed
    r = admin.patch(url, json={"note": "ok", "amount": None})
    assert r.status_code == 200


def test_delete(admin, no_ai):
    t = add(admin, category_id=find_category(admin, "Lebensmittel", "Supermarkt"))
    r = admin.delete(f"/api/transactions/{t['id']}")
    assert r.status_code == 204
    assert items(admin) == []
    r = admin.delete(f"/api/transactions/{t['id']}")
    assert r.status_code == 404


def test_overview_includes_cash_expense(admin, no_ai):
    add(admin, amount="-12.30")
    overview = admin.get("/api/overview", params={"month": "2026-11"}).json()
    assert overview["expenses"] == "12.30"


def test_manual_entry_does_not_suppress_import(admin, sample_csv, no_ai):
    acc = account(admin, iban=IBAN)
    # Same day and amount as a transaction in the CSV file
    add(admin, account_id=acc, amount="-54.32", payee="Groceries")
    result = upload(admin, sample_csv)
    assert result["account_id"] == acc
    assert (result["rows_imported"], result["rows_duplicate"]) == (7, 0)
    assert len(items(admin)) == 8
    # Importing the same file again still recognizes everything
    assert upload(admin, sample_csv)["rows_duplicate"] == 7


def test_move_to_cash_account_that_does_not_exist_yet(admin, no_ai):
    giro = account(admin)
    t = add(admin, account_id=giro)
    r = admin.patch(f"/api/transactions/{t['id']}", json={"account_id": None})
    assert r.status_code == 200
    cash = next(a for a in admin.get("/api/accounts").json() if a["is_cash"])
    assert r.json()["transaction"]["account_id"] == cash["id"]
    # Omitting the account keeps it
    r = admin.patch(f"/api/transactions/{t['id']}", json={"note": "x"})
    assert r.json()["transaction"]["account_id"] == cash["id"]
