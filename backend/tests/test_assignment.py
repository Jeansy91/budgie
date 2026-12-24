import pytest

from app.assignment import assign, clear_suggestion, suggest, unassign
from app.models import CategorySource, Transaction


def state(t: Transaction) -> tuple:
    return (
        t.category_id,
        t.category_source,
        t.rule_id,
        t.category_confidence,
        t.suggested_category_id,
        t.suggestion_confidence,
    )


@pytest.fixture
def filled() -> Transaction:
    return Transaction(
        category_id=1,
        category_source=CategorySource.model,
        rule_id=2,
        category_confidence=0.7,
        suggested_category_id=3,
        suggestion_confidence=0.3,
    )


def test_assign_replaces_everything(filled):
    assign(filled, 5, CategorySource.manual)
    assert state(filled) == (5, CategorySource.manual, None, None, None, None)


def test_assign_with_rule_and_confidence(filled):
    assign(filled, 5, CategorySource.rule, rule_id=9)
    assert state(filled) == (5, CategorySource.rule, 9, None, None, None)
    assign(filled, 6, CategorySource.model, confidence=0.9)
    assert state(filled) == (6, CategorySource.model, None, 0.9, None, None)


def test_unassign_keeps_the_suggestion(filled):
    unassign(filled)
    assert state(filled) == (None, None, None, None, 3, 0.3)


def test_suggest_and_clear_leave_the_category(filled):
    suggest(filled, 8, 0.4)
    assert state(filled) == (1, CategorySource.model, 2, 0.7, 8, 0.4)
    clear_suggestion(filled)
    assert state(filled) == (1, CategorySource.model, 2, 0.7, None, None)
