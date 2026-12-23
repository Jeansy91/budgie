"""Split transactions: API, and everything that uses categories respecting the shares."""

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import transfers
from app.ai import llm
from app.ai import service as ai
from app.config import get_settings
from app.db import SessionLocal
from app.main import app
from app.merchants.categorize import categorize_linked
from app.models import (
    CategorySource,
    MerchantAccount,
    MerchantOrder,
    OrderLinkMethod,
    OrderLinkStatus,
    Receipt,
    ReceiptItem,
    Transaction,
    TransactionOrderLink,
    TransactionSplit,
    User,
)
from app.rules import apply_rules

from .conftest import find_category
from .pdf_builder import text_pdf
from .test_transfers import IBAN_B, IBAN_FOREIGN, make_accounts, parsed, store


@pytest.fixture
def setup(admin, no_ai):
    """An account with an expense, an income and a second expense, plus category IDs."""
    a, _ = make_accounts(admin)
    store(
        a,
        parsed("Markt", "-30.00", IBAN_FOREIGN),
        parsed("Firma", "100.00", IBAN_FOREIGN),
        parsed("Kiosk", "-5.00", IBAN_FOREIGN),
    )
    # Categorized income: the overview nets all uncategorized bookings into one bucket
    transaction = tx(admin, "Firma")["id"]
    salary = find_category(admin, "Einnahmen", "Gehalt")
    assert admin.patch(f"/api/transactions/{transaction}", json={"category_id": salary}).status_code == 200
    return admin


def cat(client) -> dict[str, int]:
    return {
        "food": find_category(client, "Lebensmittel"),
        "market": find_category(client, "Lebensmittel", "Supermarkt"),
        "drinks": find_category(client, "Lebensmittel", "Getränke"),
        "clothes": find_category(client, "Shopping", "Kleidung"),
        "shopping": find_category(client, "Shopping"),
        "transfer": find_category(client, "Umbuchungen", "Transfers zwischen eigenen Konten"),
    }


def tx(client, payee: str, **params) -> dict:
    return next(t for t in client.get("/api/transactions", params=params).json()["items"] if t["payee"] == payee)


def payees(client, **params) -> set[str]:
    return {t["payee"] for t in client.get("/api/transactions", params=params).json()["items"]}


def share(category_id: int | None, amount: str, description: str = "") -> dict:
    return {"category_id": category_id, "amount": amount, "description": description}


def put_splits(client, payee: str, *shares: dict):
    return client.put(f"/api/transactions/{tx(client, payee)['id']}/splits", json={"splits": list(shares)})


def split_market(client) -> dict:
    c = cat(client)
    r = put_splits(client, "Markt", share(c["market"], "-10.00", "Essen"), share(c["clothes"], "-20.00", "Socken"))
    assert r.status_code == 200, r.text
    return r.json()


def overview(client, **params) -> dict:
    return client.get("/api/overview", params={"month": "2026-11", **params}).json()


def test_split_and_read_back(setup):
    c = cat(setup)
    out = split_market(setup)
    assert out["category_source"] == "split"
    assert out["category_id"] == c["clothes"]  # largest absolute amount
    assert out["rule_id"] is None
    assert out["receipt_count"] == 0
    assert out["splits"] == [
        share(c["market"], "-10.00", "Essen"),
        share(c["clothes"], "-20.00", "Socken"),
    ]
    detail = setup.get(f"/api/transactions/{out['id']}").json()
    assert detail["splits"] == out["splits"]
    assert tx(setup, "Markt")["splits"] == out["splits"]
    assert tx(setup, "Kiosk")["splits"] == []


def test_primary_category_on_tie_and_mixed_signs(setup):
    c = cat(setup)
    r = put_splits(setup, "Markt", share(c["market"], "-15.00"), share(c["drinks"], "-15.00"))
    assert r.json()["category_id"] == c["market"]
    r = put_splits(setup, "Markt", share(c["market"], "-33.25"), share(c["drinks"], "3.25"))
    assert r.status_code == 200, r.text
    assert [s["amount"] for s in r.json()["splits"]] == ["-33.25", "3.25"]


@pytest.mark.parametrize(
    ("amounts", "message"),
    [
        (["-30.00"], "mindestens zwei"),
        (["-10.00", "-10.00"], "genau"),
        (["-30.00", "0"], "nicht 0"),
        (["-29.999", "-0.001"], "Nachkommastellen"),
        (["-1e20", "1e20"], "Nachkommastellen"),
        (["-1e1000000", "-30.00"], "Nachkommastellen"),
        (["-0.30"] * 101, "Höchstens 100"),
    ],
)
def test_invalid_splits(setup, amounts, message):
    market = cat(setup)["market"]
    r = put_splits(setup, "Markt", *[share(market, a) for a in amounts])
    assert r.status_code == 400, r.text
    assert message in r.json()["detail"]
    assert tx(setup, "Markt")["splits"] == []


def test_description_is_cleaned(setup):
    market = cat(setup)["market"]
    r = put_splits(setup, "Markt", share(market, "-10.00", " a\x00b "), share(market, "-20.00"))
    assert r.json()["splits"][0]["description"] == "ab"


def test_split_needs_known_categories(setup):
    c = cat(setup)
    r = put_splits(setup, "Markt", share(None, "-10.00"), share(c["market"], "-20.00"))
    assert r.status_code == 400
    assert r.json()["detail"] == "Jeder Teil braucht eine Kategorie"
    r = put_splits(setup, "Markt", share(999999, "-10.00"), share(c["market"], "-20.00"))
    assert r.status_code == 404
    r = setup.put(
        f"/api/transactions/{tx(setup, 'Markt')['id']}/splits",
        json={"splits": [share(c["market"], "-30.00")]},
        headers={"Accept-Language": "en"},
    )
    assert r.json()["detail"] == "A split needs at least two shares"


def test_private_account_is_hidden(setup):
    setup.post("/api/users", json={"username": "kim", "display_name": "Kim", "password": "geheim123"})
    account = tx(setup, "Markt")["account_id"]
    admin_id = setup.get("/api/auth/me").json()["id"]
    r = setup.patch(f"/api/accounts/{account}", json={"shared": False, "member_ids": [admin_id]})
    assert r.status_code == 200, r.text
    transaction = tx(setup, "Markt")["id"]
    other = TestClient(app)
    response = other.post("/api/auth/login", json={"username": "kim", "password": "geheim123"})
    assert response.status_code == 200
    c = cat(setup)
    body = {"splits": [share(c["market"], "-10.00"), share(c["drinks"], "-20.00")]}
    response = other.put(f"/api/transactions/{transaction}/splits", json=body)
    assert response.status_code == 404
    response = other.delete(f"/api/transactions/{transaction}/splits")
    assert response.status_code == 404


def test_patch_category_removes_shares(setup):
    c = cat(setup)
    out = split_market(setup)
    r = setup.patch(f"/api/transactions/{out['id']}", json={"category_id": c["drinks"]}).json()["transaction"]
    assert (r["splits"], r["category_id"], r["category_source"]) == ([], c["drinks"], "manual")
    split_market(setup)
    r = setup.patch(f"/api/transactions/{out['id']}", json={"category_id": None}).json()["transaction"]
    assert (r["splits"], r["category_id"], r["category_source"]) == ([], None, None)
    split_market(setup)
    r = setup.patch(f"/api/transactions/{out['id']}", json={"note": "x"}).json()["transaction"]
    assert len(r["splits"]) == 2


def test_delete_splits_runs_rules_again(setup):
    c = cat(setup)
    out = split_market(setup)
    setup.post("/api/rules", json={"category_id": c["drinks"], "pattern": "Markt"})
    assert tx(setup, "Markt")["category_source"] == "split"  # rules leave it alone
    r = setup.delete(f"/api/transactions/{out['id']}/splits").json()
    assert (r["splits"], r["category_id"], r["category_source"]) == ([], c["drinks"], "rule")
    # Not split: nothing changes, a manual category is kept
    setup.patch(f"/api/transactions/{out['id']}", json={"category_id": c["market"]})
    r = setup.delete(f"/api/transactions/{out['id']}/splits").json()
    assert (r["category_id"], r["category_source"]) == (c["market"], "manual")


def test_delete_splits_runs_the_ai(setup, monkeypatch):
    seen: list[list[int]] = []
    monkeypatch.setattr(get_settings(), "ai_enabled", True)
    monkeypatch.setattr(ai, "schedule_llm", lambda _household, ids: seen.append(ids))
    monkeypatch.setattr(get_settings(), "ai_auto_threshold", 2.0)  # always unsure
    out = split_market(setup)
    r = setup.delete(f"/api/transactions/{out['id']}/splits").json()
    assert r["category_source"] is None
    assert seen == [[out["id"]]]


def test_overview_counts_shares(setup):
    c = cat(setup)
    before = overview(setup)
    split_market(setup)
    o = overview(setup)
    assert o["expenses"] == before["expenses"] == "35.00"
    assert o["income"] == "100.00"
    assert o["uncategorized_count"] == 1
    groups = {g["category_id"]: g for g in o["expense_categories"]}
    assert (groups[c["shopping"]]["amount"], groups[c["shopping"]]["count"]) == ("20.00", 1)
    assert (groups[c["food"]]["amount"], groups[c["food"]]["count"]) == ("10.00", 1)
    assert (groups[None]["amount"], groups[None]["count"]) == ("5.00", 1)
    assert o["history"][-1] == {"month": "2026-11", "income": "100.00", "expenses": "35.00"}


def test_overview_counts_a_transaction_once_per_category(setup):
    c = cat(setup)
    put_splits(
        setup,
        "Markt",
        share(c["market"], "-5.00"),
        share(c["market"], "-5.00"),
        share(c["drinks"], "-20.00"),
    )
    food = next(g for g in overview(setup)["expense_categories"] if g["category_id"] == c["food"])
    assert (food["amount"], food["count"]) == ("30.00", 1)
    assert {(s["category_id"], s["amount"], s["count"]) for s in food["children"]} == {
        (c["market"], "10.00", 1),
        (c["drinks"], "20.00", 1),
    }


def test_overview_with_transfer_share(setup):
    c = cat(setup)
    put_splits(setup, "Markt", share(c["transfer"], "-25.00"), share(c["market"], "-5.00"))
    o = overview(setup)
    assert o["transfers"] == "-25.00"
    assert o["expenses"] == "10.00"
    assert o["history"][-1]["expenses"] == "10.00"
    assert "Markt" in payees(setup, hide_transfers=True)


def test_list_filters_and_search(setup):
    c = cat(setup)
    split_market(setup)
    for category in (c["market"], c["clothes"], c["food"], c["shopping"]):
        assert payees(setup, category_id=category) == {"Markt"}
    assert payees(setup, category_id=c["drinks"]) == set()
    assert payees(setup, uncategorized=True) == {"Kiosk"}
    assert payees(setup, q="socken") == {"Markt"}


def test_delete_category_repairs_shares(setup):
    c = cat(setup)
    split_market(setup)
    response = setup.delete(f"/api/categories/{c['clothes']}")
    assert response.status_code == 204
    t = tx(setup, "Markt")
    assert t["category_source"] == "split"
    assert t["category_id"] == c["market"]  # recomputed
    assert [s["category_id"] for s in t["splits"]] == [c["market"], None]
    assert "Markt" in payees(setup, uncategorized=True)
    o = overview(setup)
    assert o["uncategorized_count"] == 2
    assert next(g for g in o["expense_categories"] if g["category_id"] is None)["amount"] == "25.00"

    # Deleting the main category takes the last share's subcategory with it
    response = setup.delete(f"/api/categories/{c['food']}")
    assert response.status_code == 204
    t = tx(setup, "Markt")
    assert (t["splits"], t["category_id"], t["category_source"]) == ([], None, None)


def test_merge_moves_shares(setup):
    c = cat(setup)
    split_market(setup)
    r = setup.post(f"/api/categories/{c['clothes']}/merge", json={"target_id": c["shopping"]})
    assert r.status_code == 400  # different levels
    shoes = setup.post("/api/categories", json={"name": "Schuhe", "parent_id": c["shopping"]}).json()["id"]
    response = setup.post(f"/api/categories/{c['clothes']}/merge", json={"target_id": shoes})
    assert response.status_code == 200
    t = tx(setup, "Markt")
    assert (t["category_id"], [s["category_id"] for s in t["splits"]]) == (shoes, [c["market"], shoes])
    # Two shares in the same category are fine
    response = setup.post(f"/api/categories/{c['market']}/merge", json={"target_id": shoes})
    assert response.status_code == 200
    assert [s["category_id"] for s in tx(setup, "Markt")["splits"]] == [shoes, shoes]


def test_automatic_categorization_leaves_splits_alone(setup, monkeypatch):
    c = cat(setup)
    # A counterparty that is one of the own accounts would normally be a detected transfer
    with SessionLocal() as db:
        t = db.scalar(select(Transaction).where(Transaction.payee == "Markt"))
        assert t is not None
        t.counterparty_iban = IBAN_B
        db.commit()
    out = split_market(setup)
    expected = (out["category_id"], out["splits"])

    def check():
        t = tx(setup, "Markt")
        assert t["category_source"] == "split"
        assert (t["category_id"], t["splits"]) == expected

    setup.post("/api/rules", json={"category_id": c["drinks"], "pattern": "Markt"})
    setup.post("/api/rules/apply", json={"overwrite_rule_results": True})
    check()
    monkeypatch.setattr(get_settings(), "ai_enabled", True)
    monkeypatch.setattr(llm, "enabled", lambda: True)
    monkeypatch.setattr(llm, "classify", lambda _text, labels, _hints: labels[0])
    with SessionLocal() as db:
        household = db.scalars(select(User)).one().household_id
        rows = db.scalars(select(Transaction).where(Transaction.id == out["id"])).all()
        assert apply_rules(db, household, rows, overwrite_rule_results=True) == 0
        assert transfers.detect_transfers(db, household, rows) == 0
        transfers.redetect(db, household)
        result = ai.categorize(db, household, rows, redo_model=True)
        assert (result.assigned, result.suggested, result.unsure_ids) == (0, 0, [])
        ai.recategorize(db, household)

        # A confirmed PayPal link triggers a new look by the AI
        merchant = MerchantAccount(household_id=household, kind="paypal", name="PayPal")
        order = MerchantOrder(
            merchant=merchant, order_number="X1", order_date=date(2026, 11, 5), total=Decimal("30"), counterparty="Shop"
        )
        db.add(order)
        db.flush()
        db.add(
            TransactionOrderLink(
                transaction_id=out["id"],
                order_id=order.id,
                method=OrderLinkMethod.manual,
                status=OrderLinkStatus.confirmed,
            )
        )
        db.flush()
        categorize_linked(db, household, [out["id"]])
        db.commit()
        _samples, own, _manual = ai.collect_samples(db, household, ai.category_index(db, household))
        assert own == 1  # only the salary, the split transaction is no training data
    ai._llm_job(household, [out["id"]])
    check()
    setup.post("/api/ai/recategorize", json={"use_llm": True})
    setup.put("/api/transfers/settings", json={"auto_detect": False})
    check()


def test_splitting_a_manual_assignment_retrains(setup, monkeypatch):
    c = cat(setup)
    calls: list[int] = []
    setup.patch(f"/api/transactions/{tx(setup, 'Markt')['id']}", json={"category_id": c["market"]})
    monkeypatch.setattr(ai, "schedule_retrain", calls.append)
    split_market(setup)
    assert len(calls) == 1


def test_shares_go_with_the_transaction(setup):
    split_market(setup)
    with SessionLocal() as db:
        t = db.scalar(select(Transaction).where(Transaction.category_source == CategorySource.split))
        assert t is not None
        db.delete(t)
        db.commit()
        assert db.scalars(select(TransactionSplit)).all() == []


# --- Sums above the list --------------------------------------------------


def sums(client, **params) -> tuple[str, str]:
    page = client.get("/api/transactions", params={"month": "2026-11", **params}).json()
    return page["sum_in"], page["sum_out"]


def test_sums_count_only_the_filtered_shares(setup):
    c = cat(setup)
    r = put_splits(
        setup,
        "Markt",
        share(c["market"], "-25.00"),
        share(c["drinks"], "-4.00"),
        share(c["clothes"], "-4.00"),
        share(c["food"], "3.00"),  # a discount or returned deposit
    )
    assert r.status_code == 200, r.text
    kiosk = tx(setup, "Kiosk")["id"]
    setup.patch(f"/api/transactions/{kiosk}", json={"category_id": c["market"]})

    assert sums(setup) == ("100.00", "-35.00")
    # Subcategory: the share of the split plus the whole unsplit booking
    assert sums(setup, category_id=c["market"]) == ("0", "-30.00")
    # Main category with its subcategories: the positive share reduces the money out
    assert sums(setup, category_id=c["food"]) == ("0", "-31.00")
    assert sums(setup, category_id=c["food"], direction="out") == ("0", "-31.00")
    assert sums(setup, category_id=c["food"], direction="in") == ("0", "-31.00")
    assert sums(setup, category_id=c["shopping"]) == ("0", "-4.00")

    for category in (c["food"], c["shopping"]):
        group = next(g for g in overview(setup)["expense_categories"] if g["category_id"] == category)
        money_in, money_out = sums(setup, category_id=category)
        assert Decimal(money_in) + Decimal(money_out) == -Decimal(group["amount"])


def test_sums_count_uncategorized_shares(setup):
    c = cat(setup)
    split_market(setup)  # -10 market, -20 clothes
    setup.delete(f"/api/categories/{c['clothes']}")
    # The uncategorized share plus the whole uncategorized booking
    assert sums(setup, uncategorized=True) == ("0", "-25.00")
    assert sums(setup, category_id=c["market"]) == ("0", "-10.00")
    # Both filters: the split matches both, and shares matching either count
    assert sums(setup, category_id=c["market"], uncategorized=True) == ("0", "-30.00")
    assert sums(setup) == ("100.00", "-35.00")


# --- Manual entries -------------------------------------------------------


def manual_split(client) -> tuple[dict, dict]:
    c = cat(client)
    r = client.post("/api/transactions", json={"booking_date": "2026-11-05", "amount": "-30.00", "payee": "Bar"})
    assert r.status_code == 201, r.text
    r = put_splits(client, "Bar", share(c["market"], "-10.00"), share(c["clothes"], "-20.00"))
    assert r.status_code == 200, r.text
    return r.json(), c


@pytest.mark.parametrize("amount", ["-31.00", "30.00"])
def test_amount_of_a_split_is_locked(setup, amount):
    t, _ = manual_split(setup)
    r = setup.patch(f"/api/transactions/{t['id']}", json={"amount": amount, "payee": "Neu"})
    assert r.status_code == 400
    assert r.json()["detail"] == (
        "Der Betrag einer aufgeteilten Buchung lässt sich nicht ändern. Hebe zuerst die Aufteilung auf."
    )
    after = tx(setup, "Bar")  # nothing of the request was applied
    assert (after["amount"], after["splits"]) == (t["amount"], t["splits"])
    r = setup.patch(f"/api/transactions/{t['id']}", json={"amount": amount}, headers={"Accept-Language": "en"})
    assert r.json()["detail"].startswith("The amount of a split transaction cannot be changed.")


def test_other_changes_keep_the_split(setup):
    t, _ = manual_split(setup)
    r = setup.patch(
        f"/api/transactions/{t['id']}", json={"amount": "-30", "payee": "Neu", "booking_date": "2026-11-06"}
    )
    assert r.status_code == 200, r.text
    out = r.json()["transaction"]
    assert (out["payee"], out["splits"], out["category_source"]) == ("Neu", t["splits"], "split")


@pytest.mark.parametrize("category", ["drinks", None])
def test_category_and_amount_together(setup, category):
    t, c = manual_split(setup)
    category_id = None if category is None else c[category]
    r = setup.patch(f"/api/transactions/{t['id']}", json={"amount": "-31.00", "category_id": category_id})
    assert r.status_code == 200, r.text
    out = r.json()["transaction"]
    assert (out["amount"], out["splits"], out["category_id"]) == ("-31.00", [], category_id)


def test_deleting_a_manual_split_removes_shares_and_receipts(setup):
    t, _ = manual_split(setup)
    pdf = text_pdf(["Bar", "Cola 30,00", "SUMME 30,00"])
    r = setup.post(f"/api/transactions/{t['id']}/receipts", files={"file": ("a.pdf", pdf, "application/pdf")})
    assert r.status_code == 201, r.text
    response = setup.delete(f"/api/transactions/{t['id']}")
    assert response.status_code == 204
    with SessionLocal() as db:
        for model in (TransactionSplit, Receipt, ReceiptItem):
            assert db.scalars(select(model)).all() == []
