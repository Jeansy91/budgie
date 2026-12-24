import json
from decimal import Decimal

import pytest

from app.models import Rule, RuleField, RuleMatch, Transaction
from app.rules import matches

from .conftest import DATA

# The same cases run in the frontend (src/lib/categories/rules.test.ts)
CASES = json.loads((DATA / "rule_cases.json").read_text(encoding="utf-8"))


def _rule(field: RuleField) -> Rule:
    return Rule(field=field, match_type=RuleMatch.contains, pattern="acme")


OUT = Transaction(payee="ACME GmbH", purpose="Invoice", amount=Decimal("-10.00"))
IN = Transaction(payee="ACME GmbH", purpose="Refund", amount=Decimal("10.00"))


@pytest.mark.parametrize(
    "field,outgoing,incoming",
    [
        (RuleField.payee, True, True),
        (RuleField.recipient, True, False),
        (RuleField.sender, False, True),
        (RuleField.purpose, False, False),
        (RuleField.any, True, True),
    ],
)
def test_rule_direction(field, outgoing, incoming):
    assert matches(_rule(field), OUT) is outgoing
    assert matches(_rule(field), IN) is incoming


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_matches_like_the_frontend(case):
    rule, tx = case["rule"], case["tx"]
    r = Rule(field=RuleField(rule["field"]), match_type=RuleMatch(rule["match_type"]), pattern=rule["pattern"])
    t = Transaction(payee=tx["payee"], purpose=tx["purpose"], amount=Decimal(tx["amount"]))
    assert matches(r, t) is case["expected"]
