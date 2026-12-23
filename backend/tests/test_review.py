"""Filters and counts behind the "to review" page: its sections must not overlap."""

from datetime import date

from fastapi.testclient import TestClient

from app.db import SessionLocal
from app.main import app
from app.models import Transaction

from .conftest import find_category
from .test_merchants import account_id, add_orders, merchant, parsed_tx, store  # noqa: F401


def listed(client, **params) -> set[str]:
    page = client.get("/api/transactions", params=params).json()
    assert page["total"] == len(page["items"])
    return {t["purpose"] for t in page["items"]}


def test_no_suggestion_and_no_order_suggestion_filters(admin, account_id, merchant):  # noqa: F811
    add_orders(merchant, {"number": "111-1111111-1111111", "date": date(2025, 3, 4), "total": "17.40"})
    store(
        account_id,
        parsed_tx("Amazon", "-17.40", date(2025, 3, 8), "order"),
        parsed_tx("Irgendwer", "-5.00", date(2025, 3, 8), "suggested"),
        parsed_tx("Niemand", "-6.00", date(2025, 3, 8), "open"),
    )
    category = find_category(admin, "Wohnen", "Miete/Kredit")
    with SessionLocal() as db:
        t = db.query(Transaction).filter(Transaction.purpose == "suggested").one()
        t.suggested_category_id, t.suggestion_confidence = category, 0.5
        db.commit()

    assert listed(admin, uncategorized=True) == {"order", "suggested", "open"}
    assert listed(admin, uncategorized=True, no_suggestion=True) == {"order", "open"}
    assert listed(admin, uncategorized=True, no_suggestion=True, no_order_suggestion=True) == {"open"}
    assert listed(admin, ai_review=True, no_order_suggestion=True) == {"suggested"}

    # A rejected order suggestion no longer hides the booking
    link = admin.get(f"/api/merchants/{merchant}/review").json()["suggestions"][0]["link_id"]
    rejected = admin.delete(f"/api/order-links/{link}")
    assert rejected.status_code == 204
    assert listed(admin, uncategorized=True, no_suggestion=True, no_order_suggestion=True) == {"order", "open"}


def test_suggested_count_only_covers_visible_accounts(admin, account_id, merchant):  # noqa: F811
    add_orders(merchant, {"number": "111-1111111-1111111", "date": date(2025, 3, 4), "total": "17.40"})
    store(account_id, parsed_tx("Amazon", "-17.40", date(2025, 3, 8), "order"))
    admin.post("/api/users", json={"username": "kim", "display_name": "Kim", "password": "geheim123"})
    other = TestClient(app)
    other.post("/api/auth/login", json={"username": "kim", "password": "geheim123"})
    assert other.get("/api/merchants").json()[0]["suggested_count"] == 1

    admin.patch(f"/api/accounts/{account_id}", json={"shared": False})
    assert other.get("/api/merchants").json()[0]["suggested_count"] == 0
    assert other.get(f"/api/merchants/{merchant}/review").json()["suggestions_count"] == 0
    assert admin.get("/api/merchants").json()[0]["suggested_count"] == 1
