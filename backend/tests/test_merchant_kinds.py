"""The merchant kinds described in `app.merchants.kinds` match what the API and the messages offer."""

from typing import get_args

from app.i18n import MESSAGES
from app.merchants.kinds import KINDS, merchant_kind
from app.schemas import MerchantAccountIn


def test_api_offers_the_described_kinds():
    assert set(get_args(MerchantAccountIn.model_fields["kind"].annotation)) == set(KINDS)


def test_every_kind_has_an_unknown_format_message():
    for kind in KINDS:
        assert f"merchants.unknown_format.{kind}" in MESSAGES


def test_unknown_kinds_are_treated_like_amazon():
    assert merchant_kind("shop") is KINDS["amazon"]
