from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.main import app

from .conftest import find_category


def upload(client, data: bytes, **form):
    return client.post("/api/imports/ing-csv", files={"file": ("umsaetze.csv", data, "text/csv")}, data=form)


def test_setup_only_once(admin):
    assert admin.get("/api/auth/setup").json() == {"needs_setup": False, "passkey_login": False}
    r = admin.post("/api/auth/setup", json={"username": "zwei", "display_name": "Zwei", "password": "geheim123"})
    assert r.status_code == 409


def test_login_logout(admin):
    fresh = TestClient(app)
    assert fresh.get("/api/auth/me").status_code == 401
    assert fresh.post("/api/auth/login", json={"username": "alex", "password": "falsch"}).status_code == 401
    r = fresh.post("/api/auth/login", json={"username": "ALEX", "password": "geheim123"})
    assert r.status_code == 200
    assert r.json()["second_factor_required"] is False and r.json()["me"]["username"] == "alex"
    assert fresh.get("/api/auth/me").json()["household_name"] == "Familie Test"
    assert fresh.post("/api/auth/logout").status_code == 204
    assert fresh.get("/api/auth/me").status_code == 401


def test_seeded_categories(admin):
    cats = admin.get("/api/categories").json()
    assert len(cats) == 14
    wohnen = cats[0]
    assert wohnen["name"] == "Wohnen" and len(wohnen["children"]) == 7
    assert next(c for c in cats if c["name"] == "Umbuchungen")["kind"] == "transfer"


def test_import_creates_account_and_skips_duplicates(admin, sample_csv):
    r = upload(admin, sample_csv)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["account_created"] is True
    assert body["rows_imported"] == 7 and body["rows_duplicate"] == 0

    again = upload(admin, sample_csv).json()
    assert again["account_created"] is False
    assert again["rows_imported"] == 0 and again["rows_duplicate"] == 7

    accounts = admin.get("/api/accounts").json()
    assert len(accounts) == 1
    assert accounts[0]["balance"] == "2345.67"
    assert accounts[0]["transaction_count"] == 7


def test_import_into_wrong_account_is_rejected(admin, sample_csv):
    acc = admin.post("/api/accounts", json={"name": "Extra", "iban": "DE02120300000000202051"}).json()
    r = upload(admin, sample_csv, account_id=str(acc["id"]))
    assert r.status_code == 400


def test_rules_categorize_on_import(admin, sample_csv, no_ai):
    supermarkt = find_category(admin, "Lebensmittel", "Supermarkt")
    r = admin.post("/api/rules", json={"category_id": supermarkt, "pattern": "rewe"})
    assert r.status_code == 201
    imp = upload(admin, sample_csv).json()
    assert imp["rows_categorized"] == 1
    rewe = admin.get("/api/transactions", params={"q": "REWE"}).json()["items"][0]
    assert rewe["category_id"] == supermarkt and rewe["category_source"] == "rule"


def test_manual_correction_with_rule(admin, sample_csv):
    upload(admin, sample_csv)
    baecker = find_category(admin, "Lebensmittel", "Bäcker/Metzger")
    items = admin.get("/api/transactions", params={"q": "Bäckerei"}).json()["items"]
    assert len(items) == 2
    r = admin.patch(f"/api/transactions/{items[0]['id']}", json={"category_id": baecker, "create_rule": True})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["transaction"]["category_source"] == "manual"
    assert body["rule"]["pattern"] == "Bäckerei Schmidt"
    assert body["other_changed"] == 1

    # A rule does not overwrite a manual assignment
    strom = find_category(admin, "Wohnen", "Strom")
    admin.post("/api/rules", json={"category_id": strom, "pattern": "Bäckerei", "priority": 10})
    admin.post("/api/rules/apply", json={"overwrite_rule_results": True})
    items = {t["id"]: t for t in admin.get("/api/transactions", params={"q": "Bäckerei"}).json()["items"]}
    assert items[body["transaction"]["id"]]["category_id"] == baecker
    other = next(t for i, t in items.items() if i != body["transaction"]["id"])
    assert other["category_id"] == strom


def test_transaction_detail(admin, sample_csv, no_ai):
    supermarkt = find_category(admin, "Lebensmittel", "Supermarkt")
    rule = admin.post("/api/rules", json={"category_id": supermarkt, "pattern": "rewe"}).json()
    upload(admin, sample_csv)
    rewe = admin.get("/api/transactions", params={"q": "REWE"}).json()["items"][0]
    r = admin.get(f"/api/transactions/{rewe['id']}")
    assert r.status_code == 200, r.text
    detail = r.json()
    assert detail["purpose"] == "REWE SAGT DANKE 12345"
    assert detail["balance_after"] == "2345.67"
    assert detail["account"]["name"] == "Girokonto"
    assert detail["import_batch"]["source"] == "ing_csv"
    assert detail["import_batch"]["filename"] == "umsaetze.csv"
    assert detail["category_source"] == "rule"
    assert detail["rule"]["id"] == rule["id"] and detail["rule"]["match_count"] == 1
    # The CSV export carries no SEPA details
    assert detail["counterparty_iban"] is None and detail["mandate_id"] is None

    assert admin.get("/api/transactions/999999").status_code == 404


def test_transaction_detail_hidden_from_other_user(admin, sample_csv):
    upload(admin, sample_csv)
    acc = admin.get("/api/accounts").json()[0]
    admin.patch(f"/api/accounts/{acc['id']}", json={"shared": False})
    tx = admin.get("/api/transactions").json()["items"][0]
    admin.post("/api/users", json={"username": "kim", "display_name": "Kim", "password": "geheim123"})
    other = TestClient(app)
    other.post("/api/auth/login", json={"username": "kim", "password": "geheim123"})
    assert other.get(f"/api/transactions/{tx['id']}").status_code == 404


def test_overview(admin, sample_csv, no_ai):
    upload(admin, sample_csv)
    sparen = find_category(admin, "Umbuchungen", "Transfers zwischen eigenen Konten")
    miete = find_category(admin, "Wohnen", "Miete/Kredit")
    gehalt = find_category(admin, "Einnahmen", "Gehalt")
    admin.post("/api/rules", json={"category_id": sparen, "pattern": "Sparen", "field": "purpose"})
    admin.post("/api/rules", json={"category_id": miete, "pattern": "Vermieter"})
    admin.post("/api/rules", json={"category_id": gehalt, "pattern": "Arbeitgeber", "match_type": "starts_with"})

    nov = admin.get("/api/overview", params={"month": "2026-11"}).json()
    assert nov["expenses"] == "1098.32"
    # Salary from Oct 30 counts towards the November budget month
    assert nov["income"] == "3200.00"
    assert nov["income_from_previous_month"] == "3200.00"
    assert nov["uncategorized_count"] == 4
    wohnen = next(c for c in nov["expense_categories"] if c["name"] == "Wohnen")
    assert wohnen["amount"] == "950.00"
    assert wohnen["children"][0]["name"] == "Miete/Kredit"

    okt = admin.get("/api/overview", params={"month": "2026-10"}).json()
    assert okt["income"] == "0.00"
    assert okt["expenses"] == "0.00"  # Transfer does not count
    assert okt["transfers"] == "-500.00"
    hist = {h["month"]: h for h in nov["history"]}
    assert hist["2026-10"]["income"] == "0.00"
    assert hist["2026-11"]["income"] == "3200.00"
    assert hist["2026-10"]["expenses"] == "0.00"
    assert hist["2026-11"]["expenses"] == "1098.32"


def test_private_account_hidden_from_other_user(admin, sample_csv):
    upload(admin, sample_csv)
    acc = admin.get("/api/accounts").json()[0]
    assert (
        admin.post("/api/users", json={"username": "anna", "display_name": "Anna", "password": "geheim456"}).status_code
        == 201
    )

    anna = TestClient(app)
    anna.post("/api/auth/login", json={"username": "anna", "password": "geheim456"})
    assert len(anna.get("/api/accounts").json()) == 1
    assert (
        anna.post("/api/users", json={"username": "x1", "display_name": "X", "password": "geheim789"}).status_code
        == 403
    )

    admin.patch(f"/api/accounts/{acc['id']}", json={"shared": False})
    assert anna.get("/api/accounts").json() == []
    assert anna.get("/api/transactions").json()["total"] == 0
    assert anna.get("/api/overview", params={"month": "2026-11"}).json()["expenses"] == "0.00"


def test_category_crud(admin):
    wohnen = find_category(admin, "Wohnen")
    r = admin.post("/api/categories", json={"name": "Müllabfuhr", "parent_id": wohnen})
    assert r.status_code == 201
    sub = r.json()
    assert sub["kind"] == "expense"
    assert admin.post("/api/categories", json={"name": "Tiefer", "parent_id": sub["id"]}).status_code == 400
    assert admin.post("/api/categories", json={"name": "Müllabfuhr", "parent_id": wohnen}).status_code == 409
    response = admin.delete(f"/api/categories/{sub['id']}")
    assert response.status_code == 204


def test_overview_of_one_account(admin, sample_csv, no_ai):
    upload(admin, sample_csv)
    cash = admin.post(
        "/api/transactions", json={"booking_date": "2026-11-05", "amount": "-12.50", "payee": "Markt"}
    ).json()["account_id"]

    nov = admin.get("/api/overview", params={"month": "2026-11", "account_id": cash}).json()
    assert (nov["income"], nov["expenses"], nov["uncategorized_count"]) == ("0.00", "12.50", 1)
    assert [c["amount"] for c in nov["expense_categories"]] == ["12.50"]
    history = {h["month"]: (h["income"], h["expenses"]) for h in nov["history"]}
    assert history["2026-11"] == ("0.00", "12.50")


def test_transaction_account_filter(admin, sample_csv, no_ai):
    upload(admin, sample_csv)
    cash = admin.post(
        "/api/transactions", json={"booking_date": "2026-11-05", "amount": "-12.50", "payee": "Markt"}
    ).json()["account_id"]

    page = admin.get("/api/transactions", params={"account_id": cash}).json()
    assert page["total"] == 1 and [t["payee"] for t in page["items"]] == ["Markt"]
    assert (page["sum_in"], page["sum_out"]) == ("0", "-12.50")


def test_transaction_direction_filter(admin, sample_csv, no_ai):
    upload(admin, sample_csv)

    def fetch(**params):
        r = admin.get("/api/transactions", params=params)
        assert r.status_code == 200, r.text
        return r.json()

    everything = fetch()
    assert all(float(t["amount"]) != 0 for t in everything["items"])

    money_in = fetch(direction="in")
    money_out = fetch(direction="out")
    assert money_in["items"] and all(float(t["amount"]) > 0 for t in money_in["items"])
    assert money_out["items"] and all(float(t["amount"]) < 0 for t in money_out["items"])
    assert money_in["total"] + money_out["total"] == everything["total"]

    # Combines with the other filters
    assert fetch(q="Bäckerei", direction="out")["total"] == 2
    assert fetch(q="Bäckerei", direction="in")["total"] == 0

    # The total counts all matches, not only the returned page
    page = fetch(direction="out", limit=1)
    assert len(page["items"]) == 1 and page["total"] == money_out["total"] > 1

    assert admin.get("/api/transactions", params={"direction": "both"}).status_code == 422


def test_transaction_sums(admin, sample_csv, no_ai):
    upload(admin, sample_csv)

    def fetch(**params):
        r = admin.get("/api/transactions", params=params)
        assert r.status_code == 200, r.text
        return r.json()

    def sums(page):
        return Decimal(page["sum_in"]), Decimal(page["sum_out"])

    def expected(items):
        amounts = [Decimal(t["amount"]) for t in items]
        return sum((a for a in amounts if a > 0), Decimal(0)), sum((a for a in amounts if a < 0), Decimal(0))

    everything = fetch(limit=1000)
    assert sums(everything) == expected(everything["items"])
    assert sums(everything)[0] > 0 > sums(everything)[1]

    # The sums cover all matches, whatever page or direction is requested
    for params in ({"direction": "in"}, {"direction": "out"}, {"limit": 1}, {"offset": 1000}):
        assert sums(fetch(**params)) == sums(everything), params

    # Every other filter applies
    for params in ({"q": "Bäckerei"}, {"month": everything["items"][0]["booking_date"][:7]}, {"uncategorized": True}):
        filtered = fetch(limit=1000, **params)
        assert sums(filtered) == expected(filtered["items"]), params
        assert sums(fetch(direction="in", **params)) == sums(filtered), params
    assert sums(fetch(q="Bäckerei")) != sums(everything)

    nothing = fetch(q="no such payee")
    assert (nothing["sum_in"], nothing["sum_out"]) == ("0", "0")


def test_transaction_custom_name(admin, sample_csv, no_ai):
    upload(admin, sample_csv)
    tx = admin.get("/api/transactions", params={"q": "REWE"}).json()["items"][0]
    url = f"/api/transactions/{tx['id']}"
    assert tx["custom_name"] is None

    r = admin.patch(url, json={"custom_name": "  Printer cartridges  "})
    assert r.status_code == 200, r.text
    assert r.json()["transaction"]["custom_name"] == "Printer cartridges"
    detail = admin.get(url).json()
    assert detail["custom_name"] == "Printer cartridges"
    assert detail["payee"] == tx["payee"] and detail["purpose"] == tx["purpose"]

    # A patch without custom_name leaves it alone
    admin.patch(url, json={"note": "Birthday"})
    assert admin.get(url).json()["custom_name"] == "Printer cartridges"

    # Search finds it by custom name and by note
    assert [t["id"] for t in admin.get("/api/transactions", params={"q": "cartridges"}).json()["items"]] == [tx["id"]]
    assert [t["id"] for t in admin.get("/api/transactions", params={"q": "birthday"}).json()["items"]] == [tx["id"]]

    for empty in ("", "   ", None):
        admin.patch(url, json={"custom_name": "Something"})
        r = admin.patch(url, json={"custom_name": empty})
        assert r.status_code == 200, r.text
        assert admin.get(url).json()["custom_name"] is None

    assert admin.patch(url, json={"custom_name": "x" * 256}).status_code == 422
    assert admin.patch(url, json={"custom_name": "x" * 255}).status_code == 200


@pytest.mark.parametrize("q", ["%", "_", "\\"])
def test_search_wildcards_are_literal(admin, no_ai, q):
    account = admin.post("/api/accounts", json={"name": "Giro"}).json()["id"]
    for payee in ("Plain", f"With {q} sign"):
        r = admin.post(
            "/api/transactions",
            json={"account_id": account, "booking_date": "2026-11-05", "amount": "-1.00", "payee": payee},
        )
        assert r.status_code == 201, r.text
    found = admin.get("/api/transactions", params={"q": f" {q} "}).json()["items"]
    assert [t["payee"] for t in found] == [f"With {q} sign"]
