"""Moving subcategories and merging categories."""

import pytest
from sqlalchemy import select

from app.ai import service as ai
from app.db import SessionLocal
from app.models import BudgetSettings, Category, CategoryKind, CategorySource, Household, Transaction

from .conftest import find_category
from .test_transfers import IBAN_B, make_accounts, parsed, store

EN = {"Accept-Language": "en"}


@pytest.fixture
def account(admin, no_ai) -> int:
    return make_accounts(admin)[0]


def create(client, name: str, parent_id: int | None = None, kind: str = "expense") -> int:
    r = client.post("/api/categories", json={"name": name, "parent_id": parent_id, "kind": kind})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def tree(client) -> dict[int, dict]:
    mains = client.get("/api/categories").json()
    return {c["id"]: c for main in mains for c in [main, *main["children"]]}


def txs(client) -> dict[str, dict]:
    return {t["payee"]: t for t in client.get("/api/transactions").json()["items"]}


def rule(client, category_id: int, pattern: str) -> int:
    r = client.post("/api/rules", json={"category_id": category_id, "pattern": pattern})
    assert r.status_code in (200, 201), r.text
    return r.json()["id"]


def rules(client) -> dict[int, int]:
    return {r["id"]: r["category_id"] for r in client.get("/api/rules").json()}


def assign(client, payee: str, category_id: int) -> None:
    r = client.patch(f"/api/transactions/{txs(client)[payee]['id']}", json={"category_id": category_id})
    assert r.status_code == 200, r.text


def move(client, category_id: int, parent_id: int, headers=None, **extra):
    return client.patch(f"/api/categories/{category_id}", json={"parent_id": parent_id, **extra}, headers=headers)


def merge(client, source: int, target: int):
    return client.post(f"/api/categories/{source}/merge", json={"target_id": target})


def salary_ids(client) -> list[int]:
    return client.get("/api/budget-month/settings").json()["salary_category_ids"]


def set_salary(client, *ids: int) -> None:
    r = client.put("/api/budget-month/settings", json={"salary_category_ids": list(ids)})
    assert r.status_code == 200, r.text


def overview(client) -> dict:
    return client.get("/api/overview", params={"month": "2026-11"}).json()


# --- Moving ----------------------------------------------------------------


def test_move_keeps_transactions_and_rules(admin, account):
    sub = find_category(admin, "Lebensmittel", "Drogerie")
    target = find_category(admin, "Gesundheit")
    rule_id = rule(admin, sub, "dm")
    store(account, parsed("dm", "-10.00", None))
    last = max(c["sort_order"] for c in tree(admin)[target]["children"])

    r = move(admin, sub, target)
    assert r.status_code == 200, r.text
    assert r.json() == {
        "id": sub,
        "name": "Drogerie",
        "parent_id": target,
        "kind": "expense",
        "sort_order": last + 1,
        "children": [],
    }
    assert tree(admin)[target]["children"][-1]["id"] == sub
    assert sub not in [c["id"] for c in tree(admin)[find_category(admin, "Lebensmittel")]["children"]]
    assert (txs(admin)["dm"]["category_id"], txs(admin)["dm"]["rule_id"]) == (sub, rule_id)
    assert rules(admin) == {rule_id: sub}
    # Still a default category, and moving to the current parent changes nothing
    assert admin.get("/api/categories", headers=EN).json()[6]["children"][-1]["name"] == "Drugstore"
    assert move(admin, sub, target).json()["sort_order"] == last + 1
    assert admin.patch(f"/api/categories/{sub}", json={"parent_id": None}).json()["parent_id"] == target


def test_move_invalid(admin):
    sub = find_category(admin, "Versicherungen", "Sonstige")
    main = find_category(admin, "Lebensmittel")
    r = move(admin, main, find_category(admin, "Wohnen"))
    assert (r.status_code, r.json()["detail"]) == (400, "Hauptkategorien lassen sich nicht verschieben")
    assert move(admin, sub, find_category(admin, "Lebensmittel", "Supermarkt")).status_code == 400
    assert move(admin, sub, 99999).status_code == 404

    # Same stored name, and same translated name of a default category
    create(admin, "Sonstige", main)
    r = move(admin, sub, main)
    assert r.status_code == 409
    assert "Lebensmittel" in r.json()["detail"]
    create(admin, "supermarket", find_category(admin, "Wohnen"))
    r = move(admin, find_category(admin, "Lebensmittel", "Supermarkt"), find_category(admin, "Wohnen"), headers=EN)
    assert r.status_code == 409
    assert r.json()["detail"] == "“Housing” already has a subcategory with this name. Merge the two instead."

    # The new name is checked when renaming in the same request
    assert move(admin, sub, main, name="Supermarkt").status_code == 409
    assert tree(admin)[sub]["name"] == "Sonstige"
    r = move(admin, sub, main, name="Versicherung Sonstige")
    assert r.status_code == 200, r.text
    assert (r.json()["name"], r.json()["parent_id"]) == ("Versicherung Sonstige", main)


def test_other_household_is_not_found(admin):
    with SessionLocal() as db:
        household = Household(name="Andere Familie")
        db.add(household)
        db.flush()
        main = Category(household_id=household.id, name="Fremd", kind=CategoryKind.expense)
        main.children = [Category(household_id=household.id, name="Kind", kind=CategoryKind.expense)]
        db.add(main)
        db.commit()
        foreign_main, foreign_sub = main.id, main.children[0].id
    own = find_category(admin, "Lebensmittel", "Supermarkt")
    assert move(admin, own, foreign_main).status_code == 404
    assert move(admin, foreign_sub, find_category(admin, "Lebensmittel")).status_code == 404
    assert merge(admin, own, foreign_sub).status_code == 404
    assert merge(admin, foreign_sub, own).status_code == 404


def test_move_and_kind_change_update_overview(admin, account):
    sub = find_category(admin, "Finanzen", "Steuern")
    store(account, parsed("Finanzamt", "300.00", None))
    assign(admin, "Finanzamt", sub)
    assert (overview(admin)["income"], overview(admin)["expenses"]) == ("0.00", "-300.00")
    assert move(admin, sub, find_category(admin, "Einnahmen")).json()["kind"] == "income"
    assert (overview(admin)["income"], overview(admin)["expenses"]) == ("300.00", "0.00")


def test_kind_change_recomputes_budget_month(admin, account):
    main = create(admin, "Job", kind="expense")
    sub = create(admin, "Lohn", main)
    set_salary(admin, sub)
    store(account, parsed("Firma", "3000.00", None, day=28))
    assign(admin, "Firma", sub)
    assert txs(admin)["Firma"]["budget_date"] == "2026-11-28"
    assert admin.patch(f"/api/categories/{main}", json={"kind": "income"}).status_code == 200
    assert txs(admin)["Firma"]["budget_date"] == "2026-12-01"


def test_move_keeps_salary_status(admin, account):
    main = create(admin, "Job", kind="income")
    sub = create(admin, "Lohn", main)
    set_salary(admin, main)
    store(account, parsed("Firma", "3000.00", None, day=28))
    assign(admin, "Firma", sub)

    assert move(admin, sub, find_category(admin, "Einnahmen")).status_code == 200
    assert salary_ids(admin) == sorted([main, sub])
    assert txs(admin)["Firma"]["budget_date"] == "2026-12-01"
    # Under a salary main category nothing needs to be added
    other = create(admin, "Bonus", find_category(admin, "Einnahmen"), "income")
    assert move(admin, other, main).status_code == 200
    assert salary_ids(admin) == sorted([main, sub])


# --- Merging ---------------------------------------------------------------


def test_merge_subcategories(admin, account):
    source = find_category(admin, "Lebensmittel", "Getränke")
    target = find_category(admin, "Freizeit", "Hobbys")
    old_rule = rule(admin, source, "Getraenkemarkt")
    other_rule = rule(admin, target, "Getraenkemarkt")  # a duplicate is kept
    store(account, parsed("Getraenkemarkt", "-20.00", None), parsed("Kiosk", "-2.00", None), parsed("X", "-1.00", None))
    assign(admin, "Kiosk", source)
    with SessionLocal() as db:
        t = db.scalars(select(Transaction).where(Transaction.payee == "X")).one()
        t.suggested_category_id, t.suggestion_confidence = source, 0.4
        db.commit()
    before = txs(admin)

    r = merge(admin, source, target)
    assert r.status_code == 200, r.text
    assert r.json()["id"] == target
    assert source not in tree(admin)
    after = txs(admin)
    for payee in ("Getraenkemarkt", "Kiosk"):
        assert after[payee] == {**before[payee], "category_id": target}
    assert after["X"]["suggested_category_id"] == target
    assert rules(admin) == {old_rule: target, other_rule: target}
    # Later imports use the repointed rule
    store(account, parsed("Getraenkemarkt", "-30.00", None, day=9))
    newest = txs(admin)["Getraenkemarkt"]
    assert (newest["category_id"], newest["category_source"]) == (target, "rule")


def test_merge_main_categories(admin, account):
    source = create(admin, "Alltag", kind="income")
    source_same = create(admin, "Supermarkt", source)
    source_own = create(admin, "Wochenmarkt", source)
    target = find_category(admin, "Lebensmittel")
    target_same = find_category(admin, "Lebensmittel", "Supermarkt")
    last = max(c["sort_order"] for c in tree(admin)[target]["children"])
    rule_ids = [rule(admin, c, str(c)) for c in (source, source_same, source_own)]
    store(account, parsed("A", "-1.00", None), parsed("B", "-2.00", None), parsed("C", "-3.00", None))
    for payee, category in zip("ABC", (source, source_same, source_own), strict=True):
        assign(admin, payee, category)

    r = merge(admin, source, target)
    assert r.status_code == 200, r.text
    children = {c["id"]: c for c in r.json()["children"]}
    assert r.json()["id"] == target
    assert source_same not in children
    assert (children[source_own]["sort_order"], children[source_own]["kind"]) == (last + 1, "expense")
    assert source not in tree(admin) and source_same not in tree(admin)
    got = txs(admin)
    assert [got[p]["category_id"] for p in "ABC"] == [target, target_same, source_own]
    assert {got[p]["category_source"] for p in "ABC"} == {"manual"}
    assert rules(admin) == dict(zip(rule_ids, (target, target_same, source_own), strict=True))


def test_merge_invalid(admin):
    main = find_category(admin, "Lebensmittel")
    sub = find_category(admin, "Lebensmittel", "Supermarkt")
    for source, target in ((sub, sub), (main, main), (sub, main), (main, sub)):
        assert merge(admin, source, target).status_code == 400
    assert merge(admin, sub, 99999).status_code == 404
    assert {main, sub} <= set(tree(admin))


def test_merge_keeps_salary_status(admin, account):
    salary = find_category(admin, "Einnahmen", "Gehalt")
    target = find_category(admin, "Einnahmen", "Erstattungen")
    store(account, parsed("Firma", "3000.00", None, day=28))
    assign(admin, "Firma", salary)
    assert salary_ids(admin) == [salary]
    assert merge(admin, salary, target).status_code == 200
    assert salary_ids(admin) == [target]
    assert txs(admin)["Firma"]["budget_date"] == "2026-12-01"


def test_merge_main_categories_keeps_salary_status_per_subcategory(admin, account):
    source = create(admin, "Job", kind="income")
    same = create(admin, "Gehalt", source)
    own = create(admin, "Bonus", source)
    target = find_category(admin, "Einnahmen")
    target_same = find_category(admin, "Einnahmen", "Gehalt")
    set_salary(admin, source)
    assert merge(admin, source, target).status_code == 200
    # Neither the deleted categories nor the whole target main category are listed
    assert salary_ids(admin) == sorted([own, target_same])
    assert same not in tree(admin)


# --- Transfers and AI ------------------------------------------------------


def test_transfer_detection_follows_merged_default_category(admin, account):
    default = find_category(admin, "Umbuchungen", "Transfers zwischen eigenen Konten")
    create(admin, "Depot", find_category(admin, "Umbuchungen"), "transfer")
    main = create(admin, "Intern", kind="transfer")
    target = create(admin, "Umschichtung", main)
    store(account, parsed("Eins", "-100.00", IBAN_B))
    assert merge(admin, default, target).status_code == 200
    store(account, parsed("Zwei", "-50.00", IBAN_B))
    assert [txs(admin)[p]["category_id"] for p in ("Eins", "Zwei")] == [target, target]
    assert txs(admin)["Zwei"]["category_source"] == "transfer"


def test_transfer_detection_skips_default_category_moved_to_expenses(admin, account):
    default = find_category(admin, "Umbuchungen", "Transfers zwischen eigenen Konten")
    other = create(admin, "Depot", find_category(admin, "Umbuchungen"), "transfer")
    assert move(admin, default, find_category(admin, "Finanzen")).status_code == 200
    store(account, parsed("Umbuchung", "-100.00", IBAN_B))
    assert txs(admin)["Umbuchung"]["category_id"] == other


def test_moved_default_category_keeps_its_examples(admin):
    sub = find_category(admin, "Lebensmittel", "Supermarkt")
    with SessionLocal() as db:
        household_id = db.get(Category, sub).household_id  # type: ignore[union-attr]

    def examples() -> int:
        with SessionLocal() as db:
            samples, _, _ = ai.collect_samples(db, household_id, ai.category_index(db, household_id))
        return sum(s.category_id == sub for s in samples)

    before = examples()
    assert before > 0
    assert move(admin, sub, create(admin, "Einkauf")).status_code == 200
    assert examples() == before


def test_outdated_model_never_assigns_a_merged_category(admin, monkeypatch):
    source = find_category(admin, "Lebensmittel", "Supermarkt")
    account = make_accounts(admin)[0]
    store(account, parsed("REWE Markt GmbH", "-25.00", None, day=1))  # trains the first model
    assert txs(admin)["REWE Markt GmbH"]["category_id"] == source
    retrained: list[int] = []
    monkeypatch.setattr(ai, "schedule_retrain", retrained.append)

    assert merge(admin, source, find_category(admin, "Lebensmittel", "Getränke")).status_code == 200
    assert len(retrained) == 1
    store(account, parsed("REWE Markt GmbH", "-26.00", None, day=2))
    newest = txs(admin)["REWE Markt GmbH"]
    assert source not in (newest["category_id"], newest["suggested_category_id"])


def test_move_with_rename_ignores_siblings_of_the_old_main_category(admin):
    sub = find_category(admin, "Wohnen", "Gas/Heizung")
    target = find_category(admin, "Lebensmittel")
    r = admin.patch(f"/api/categories/{sub}", json={"name": "Strom", "parent_id": target})
    assert r.status_code == 200, r.text
    assert (r.json()["name"], r.json()["parent_id"]) == ("Strom", target)


# --- Deleting --------------------------------------------------------------


def delete(client, category_id: int) -> None:
    r = client.delete(f"/api/categories/{category_id}")
    assert r.status_code == 204, r.text


def save_as_read(client) -> None:
    """Saves the budget settings the way the UI does: with what it read."""
    settings = client.get("/api/budget-month/settings").json()
    r = client.put("/api/budget-month/settings", json=settings)
    assert r.status_code == 200, r.text


@pytest.mark.parametrize("delete_main", [False, True])
def test_delete_salary_category(admin, account, delete_main):
    salary = find_category(admin, "Einnahmen", "Gehalt")
    other = find_category(admin, "Gesundheit")
    set_salary(admin, salary, other)
    store(account, parsed("Arbeitgeber", "3000.00", None, day=30))
    assign(admin, "Arbeitgeber", salary)
    assert txs(admin)["Arbeitgeber"]["budget_date"] == "2026-12-01"

    delete(admin, find_category(admin, "Einnahmen") if delete_main else salary)

    assert txs(admin)["Arbeitgeber"]["budget_date"] == "2026-11-30"
    with SessionLocal() as db:
        assert db.scalars(select(BudgetSettings.salary_category_ids)).one() == [other]
    save_as_read(admin)


def test_settings_report_only_existing_salary_categories(admin, account):
    """Households that deleted a salary category earlier still have its ID stored."""
    salary = find_category(admin, "Einnahmen", "Gehalt")
    assert salary_ids(admin) == [salary]
    with SessionLocal() as db:
        foreign = Household(name="Andere")
        db.add(foreign)
        db.flush()
        theirs = Category(household_id=foreign.id, name="Gehalt", kind=CategoryKind.income)
        db.add(theirs)
        db.flush()
        settings = db.scalars(select(BudgetSettings).where(BudgetSettings.household_id != foreign.id)).one()
        settings.salary_category_ids = [salary, theirs.id, 99999]
        db.commit()
    assert salary_ids(admin) == [salary]
    save_as_read(admin)


def test_delete_clears_confidences(admin, account):
    gone = find_category(admin, "Gesundheit")
    kept = find_category(admin, "Lebensmittel")
    store(account, parsed("Sicher", "-1.00", None), parsed("Unsicher", "-2.00", None), parsed("Andere", "-3.00", None))
    with SessionLocal() as db:
        rows = {t.payee: t for t in db.scalars(select(Transaction))}
        sure = rows["Sicher"]
        sure.category_id, sure.category_source, sure.category_confidence = gone, CategorySource.model, 0.9
        rows["Unsicher"].suggested_category_id, rows["Unsicher"].suggestion_confidence = gone, 0.4
        rows["Andere"].suggested_category_id, rows["Andere"].suggestion_confidence = kept, 0.3
        db.commit()

    delete(admin, gone)

    with SessionLocal() as db:
        rows = {t.payee: t for t in db.scalars(select(Transaction))}
        assert (rows["Sicher"].category_id, rows["Sicher"].category_confidence) == (None, None)
        assert (rows["Unsicher"].suggested_category_id, rows["Unsicher"].suggestion_confidence) == (None, None)
        assert (rows["Andere"].suggested_category_id, rows["Andere"].suggestion_confidence) == (kept, 0.3)
