"""Characterization tests: what categorizing leaves unsure goes to the language model, after the commit."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal

import httpx
import pytest
from sqlalchemy import select

from app.ai import llm
from app.ai import service as ai
from app.config import get_settings
from app.db import SessionLocal
from app.models import (
    MerchantOrder,
    OrderLinkMethod,
    OrderLinkStatus,
    Transaction,
    TransactionOrderLink,
)

from .conftest import find_category
from .test_merchants import parsed_tx, store
from .test_paypal import add_payments
from .test_transfers import IBAN_B, make_accounts, parsed
from .test_transfers import store as store_on_account

LABEL = "Freizeit › Hobbys"


class FakeModel:
    """Stands in for Ollama and records what was committed when it was asked."""

    def __init__(self, monkeypatch):
        self.monkeypatch = monkeypatch
        self.scheduled: list[list[int]] = []
        self.prompts: list[str] = []
        self.seen: list[object] = []
        # Reads the database in a new session, so it only sees committed data
        self.observe = lambda db: None
        schedule = ai.schedule_llm

        def spy(household_id: int, ids: list[int]) -> None:
            self.scheduled.append(list(ids))
            schedule(household_id, ids)

        monkeypatch.setattr(ai, "schedule_llm", spy)
        monkeypatch.setattr(llm.httpx, "post", self._post)

    def enable(self) -> None:
        """Only from now on: the test data before must stay as it is."""
        self.monkeypatch.setattr(get_settings(), "ollama_url", "http://ollama:11434")
        self.scheduled.clear()

    def _post(self, url, json=None, timeout=None):
        with SessionLocal() as db:
            self.seen.append(self.observe(db))
        self.prompts.append(json["messages"][1]["content"])
        return httpx.Response(200, json={"message": {"content": _answer()}}, request=httpx.Request("POST", url))


def _answer() -> str:
    return json.dumps({"kategorie": LABEL})


@pytest.fixture
def model(monkeypatch) -> FakeModel:
    monkeypatch.setattr(get_settings(), "ai_auto_threshold", 0.999)
    return FakeModel(monkeypatch)


def listed(client) -> dict[str, dict]:
    return {t["payee"]: t for t in client.get("/api/transactions").json()["items"]}


def test_new_manual_transaction_goes_to_the_language_model(admin, model):
    hobbies = find_category(admin, "Freizeit", "Hobbys")
    entry = {"booking_date": "2026-11-05", "amount": "-79.00"}
    assert admin.post("/api/transactions", json={**entry, "payee": "Older entry"}).status_code == 201
    model.enable()
    model.observe = lambda db: [t.payee for t in db.query(Transaction).order_by(Transaction.id)]

    r = admin.post("/api/transactions", json={**entry, "payee": "Modellbau Krause"})

    assert r.status_code == 201
    assert model.scheduled == [[r.json()["id"]]]
    assert model.seen == [["Older entry", "Modellbau Krause"]]
    assert len(model.prompts) == 1 and "Modellbau Krause" in model.prompts[0]
    got = listed(admin)
    assert (got["Modellbau Krause"]["category_id"], got["Modellbau Krause"]["category_source"]) == (hobbies, "llm")
    assert got["Older entry"]["category_id"] is None


def test_new_manual_transaction_with_category_is_not_sent(admin, model):
    model.enable()
    body = {"booking_date": "2026-11-05", "amount": "-79.00", "payee": "Modellbau Krause"}
    body["category_id"] = find_category(admin, "Freizeit", "Hobbys")
    assert admin.post("/api/transactions", json=body).status_code == 201
    assert model.scheduled == [] and model.prompts == []


def test_released_transfers_go_to_the_language_model(admin, model):
    hobbies = find_category(admin, "Freizeit", "Hobbys")
    giro, _savings = make_accounts(admin)
    store_on_account(giro, parsed("Modellbau Krause", "-79", IBAN_B), parsed("Older entry", "-12", None, day=6))
    released = listed(admin)["Modellbau Krause"]
    assert released["category_source"] == "transfer"
    model.enable()
    model.observe = lambda db: db.get(Transaction, released["id"]).category_source

    r = admin.put("/api/transfers/settings", json={"auto_detect": False, "extra_accounts": []})

    assert r.status_code == 200 and r.json()["changed"] == 1
    assert model.scheduled == [[released["id"]]]
    assert model.seen == [None]  # the release was committed before the model was asked
    assert len(model.prompts) == 1 and "Modellbau Krause" in model.prompts[0]
    got = listed(admin)
    assert (got["Modellbau Krause"]["category_id"], got["Modellbau Krause"]["category_source"]) == (hobbies, "llm")
    assert got["Older entry"]["category_id"] is None


def test_confirmed_paypal_merchant_goes_to_the_language_model(admin, model):
    hobbies = find_category(admin, "Freizeit", "Hobbys")
    account = admin.post("/api/accounts", json={"name": "Giro"}).json()["id"]
    merchant = admin.post("/api/merchants", json={"kind": "paypal"}).json()["id"]
    store(
        account,
        parsed_tx("PayPal Europe", "-79.00", date(2026, 3, 5), "Lastschrift"),
        parsed_tx("Older entry", "-12.00", date(2026, 3, 6)),
    )
    payment = listed(admin)["PayPal Europe"]
    assert payment["category_id"] is None
    add_payments(
        merchant,
        {"number": "TX1", "date": date(2026, 3, 4), "total": Decimal("79.00"), "counterparty": "Modellbau Krause"},
    )
    with SessionLocal() as db:
        link = TransactionOrderLink(
            transaction_id=payment["id"],
            order_id=db.scalars(select(MerchantOrder.id)).one(),
            method=OrderLinkMethod.amount,
            status=OrderLinkStatus.suggested,
        )
        db.add(link)
        db.commit()
        link_id = link.id
    model.enable()
    model.observe = lambda db: db.get(TransactionOrderLink, link_id).status

    assert admin.post(f"/api/order-links/{link_id}/confirm").status_code == 200

    assert model.scheduled == [[payment["id"]]]
    assert model.seen == [OrderLinkStatus.confirmed]
    assert len(model.prompts) == 1 and "Modellbau Krause" in model.prompts[0]
    got = listed(admin)
    assert (got["PayPal Europe"]["category_id"], got["PayPal Europe"]["category_source"]) == (hobbies, "llm")
    assert got["Older entry"]["category_id"] is None
