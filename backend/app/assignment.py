"""How a transaction holds its category: the assignment itself and the AI's suggestion.

Assignments go through here, so that no caller forgets one of the fields that
belong together. Deleting or merging categories adjusts them in bulk
elsewhere. Nothing here commits.
"""

from __future__ import annotations

from .models import CategorySource, Transaction


def assign(
    t: Transaction,
    category_id: int | None,
    source: CategorySource,
    *,
    rule_id: int | None = None,
    confidence: float | None = None,
) -> None:
    """Sets the category and where it came from. A pending suggestion is obsolete then.

    `category_id` is only None for a split without any categorized share.
    """
    t.category_id, t.category_source, t.rule_id = category_id, source, rule_id
    t.category_confidence = confidence
    clear_suggestion(t)


def unassign(t: Transaction) -> None:
    """Makes the transaction uncategorized. The suggestion is separate, see `clear_suggestion`."""
    t.category_id, t.category_source, t.rule_id = None, None, None
    t.category_confidence = None


def suggest(t: Transaction, category_id: int, confidence: float) -> None:
    t.suggested_category_id, t.suggestion_confidence = category_id, confidence


def clear_suggestion(t: Transaction) -> None:
    t.suggested_category_id, t.suggestion_confidence = None, None
