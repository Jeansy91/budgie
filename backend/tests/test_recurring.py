"""Detection of recurring payments, without a database. All payments are made up."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app import recurring
from app.recurring import Payment, Series

REFERENCE = date(2026, 11, 30)


def pay(*rows: tuple[str, str] | tuple[str, str, str]) -> list[Payment]:
    """Rows of (ISO date, amount[, mandate])."""
    return [
        Payment(i + 1, date.fromisoformat(r[0]), Decimal(r[1]), r[2] if len(r) > 2 else None)
        for i, r in enumerate(rows)
    ]


def monthly(amounts: list[str], day: int = 3, first: int = 1) -> list[tuple[str, str]]:
    return [(f"2026-{first + i:02d}-{day:02d}", a) for i, a in enumerate(amounts)]


def days(amount: str, *dates: str) -> list[tuple[str, str]]:
    return [(d, amount) for d in dates]


def weekly(amounts: list[str]) -> list[tuple[str, str]]:
    return [((date(2026, 6, 6) + timedelta(weeks=i)).isoformat(), a) for i, a in enumerate(amounts)]


def found(payments: list[Payment], reference: date = REFERENCE) -> list[tuple]:
    """The running series as (rhythm, latest amount, payments, price change)."""
    result = []
    for series in recurring.find_series(payments):
        if not recurring.is_running(series, reference):
            continue
        change = recurring.recent_change(series, reference)
        result.append(
            (
                series.rhythm.name,
                str(series.last.amount),
                len(series.run),
                None if change is None else (str(change.before), str(change.now), change.since.isoformat()),
            )
        )
    return sorted(result, key=str)


def row(rhythm: str, amount: str, count: int, change: tuple[str, str, str] | None = None) -> tuple:
    return (rhythm, amount, count, change)


# 31 October 2026 is a Saturday, and holidays move a standing order by a few days
CHANGING_DAYS = ("2026-06-01", "2026-07-03", "2026-07-30", "2026-09-01", "2026-10-02", "2026-11-02")

FOUND = {
    "rent": (pay(*monthly(["850.00"] * 11)), [row("monthly", "850.00", 11)]),
    "standing order on changing days": (pay(*days("120.00", *CHANGING_DAYS)), [row("monthly", "120.00", 6)]),
    "insurance yearly": (
        pay(*days("189.40", "2024-01-15", "2025-01-15", "2026-01-15")),
        [row("yearly", "189.40", 3)],
    ),
    "yearly, paid twice": (pay(*days("89.90", "2025-03-10", "2026-03-09")), [row("yearly", "89.90", 2)]),
    "yearly with a small increase each time": (
        pay(("2024-02-01", "100.00"), ("2025-02-03", "104.00"), ("2026-02-02", "109.00")),
        [row("yearly", "109.00", 3, ("104.00", "109.00", "2026-02-02"))],
    ),
    "insurance quarterly": (
        pay(*days("64.30", "2026-01-02", "2026-04-01", "2026-07-01", "2026-10-01")),
        [row("quarterly", "64.30", 4)],
    ),
    "every four months": (
        pay(*days("73.45", "2026-02-02", "2026-06-02", "2026-10-01")),
        [row("four_months", "73.45", 3)],
    ),
    "every four months with one missing payment": (
        pay(*days("73.45", "2025-02-03", "2025-06-02", "2026-02-02", "2026-06-02", "2026-10-01")),
        [row("four_months", "73.45", 5)],
    ),
    "only two payments four months apart": (pay(*days("73.45", "2026-06-02", "2026-10-01")), []),
    "half-yearly": (pay(*days("42.00", "2026-01-07", "2026-07-06")), [row("half_year", "42.00", 2)]),
    "every two months": (
        pay(*days("55.08", "2026-03-15", "2026-05-15", "2026-07-15", "2026-09-15", "2026-11-16")),
        [row("two_months", "55.08", 5)],
    ),
    "every two months with one missing payment": (
        pay(*days("55.08", "2026-01-15", "2026-03-16", "2026-07-15", "2026-09-15", "2026-11-16")),
        [row("two_months", "55.08", 5)],
    ),
    "streaming with a price rise": (
        pay(*monthly(["9.99"] * 2 + ["11.99"] * 9, day=12)),
        [row("monthly", "11.99", 11, ("9.99", "11.99", "2026-03-12"))],
    ),
    "price cut": (
        pay(*monthly(["30.00"] * 8 + ["25.00"] * 3)),
        [row("monthly", "25.00", 11, ("30.00", "25.00", "2026-09-03"))],
    ),
    "new price paid once is not lasting yet": (
        pay(*monthly(["9.99"] * 10 + ["11.99"])),
        [row("monthly", "11.99", 11)],
    ),
    "phone bill with small variations": (
        pay(*monthly(["39.99", "41.23", "39.99", "40.50", "39.99", "42.10", "39.99"], first=5)),
        [row("monthly", "39.99", 7)],
    ),
    "one missing month": (
        pay(*days("17.50", "2026-05-03", "2026-06-03", "2026-08-03", "2026-09-03", "2026-10-03", "2026-11-03")),
        [row("monthly", "17.50", 6)],
    ),
    "31 January, then 28 February": (
        pay(*days("75.00", "2026-08-31", "2026-09-30", "2026-10-31", "2026-11-30")),
        [row("monthly", "75.00", 4)],
    ),
    "short February": (
        pay(*days("75.00", "2026-01-31", "2026-02-28", "2026-03-31")),
        [],  # ended by November, see below
    ),
    "started two months ago": (pay(*days("12.00", "2026-10-05", "2026-11-05")), []),
    "started three months ago": (pay(*monthly(["12.00"] * 3, first=9)), [row("monthly", "12.00", 3)]),
    "cancelled subscription": (pay(*monthly(["7.99"] * 8)), []),
    "two contracts with one insurer": (
        pay(*monthly(["12.50"] * 11, day=1), *monthly(["48.00"] * 11, day=1)),
        [row("monthly", "12.50", 11), row("monthly", "48.00", 11)],
    ),
    "two contracts told apart by mandate": (
        pay(
            *[(d, a, "M-1") for d, a in monthly(["20.00"] * 11, day=1)],
            *[(d, a, "M-2") for d, a in monthly(["21.00"] * 11, day=15)],
        ),
        [row("monthly", "20.00", 11), row("monthly", "21.00", 11)],
    ),
    "two contracts with the same amount on different days": (
        pay(*monthly(["15.00"] * 11, day=1), *monthly(["15.00"] * 11, day=15)),
        [row("monthly", "15.00", 11), row("monthly", "15.00", 11)],
    ),
    "two contracts with the same amount on the same day": (
        pay(*monthly(["15.00"] * 11), *monthly(["15.00"] * 11)),
        [row("monthly", "15.00", 11), row("monthly", "15.00", 11)],
    ),
    "one extra payment of the same amount": (
        pay(*monthly(["850.00"] * 11), ("2026-06-19", "850.00")),
        [row("monthly", "850.00", 11)],
    ),
    "subscription among many shop orders": (
        pay(
            *monthly(["8.99"] * 11, day=7),
            *days("23.45", "2026-01-12"),
            *days("61.00", "2026-02-19"),
            *days("14.20", "2026-02-27"),
            *days("112.90", "2026-05-15"),
            *days("33.33", "2026-09-22"),
        ),
        [row("monthly", "8.99", 11)],
    ),
    "restarted after a pause": (
        pay(*monthly(["5.00"] * 3), *monthly(["5.00"] * 4, first=8)),
        [row("monthly", "5.00", 4)],
    ),
    "shop with many different amounts": (
        pay(
            *weekly(["23.10", "54.00", "12.99", "78.45", "33.00", "19.99", "45.50", "9.90", "61.20", "27.30"]),
            *days("19.99", "2026-09-02", "2026-11-19"),
        ),
        [],
    ),
    "PayPal with many different amounts": (
        pay(
            ("2026-03-02", "14.99"),
            ("2026-03-28", "40.00"),
            ("2026-04-11", "8.49"),
            ("2026-05-30", "40.00"),
            ("2026-06-03", "22.00"),
            ("2026-07-19", "15.49"),
            ("2026-09-08", "40.00"),
            ("2026-10-01", "5.00"),
            ("2026-11-23", "64.90"),
        ),
        [],
    ),
    "supermarket": (
        pay(*weekly(["54.12", "61.80", "47.33", "66.05", "52.90", "58.41", "49.99", "71.20", "55.00", "63.35"] * 2)),
        [],
    ),
    "supermarket with the same amount every week": (pay(*weekly(["50.00"] * 26)), []),
    "groceries about once a month": (
        pay(("2026-07-04", "54.10"), ("2026-08-08", "81.35"), ("2026-09-05", "47.80"), ("2026-10-03", "66.20")),
        [],
    ),
    "fuel monthly": (
        pay(
            ("2026-06-03", "71.40"),
            ("2026-07-06", "68.02"),
            ("2026-08-02", "84.15"),
            ("2026-09-07", "62.90"),
            ("2026-10-04", "77.31"),
            ("2026-11-05", "59.80"),
        ),
        [],
    ),
    "bakery once a month, two similar amounts half a year apart": (
        pay(
            *monthly(
                ["8.38", "12.90", "15.15", "9.40", "11.70", "10.15", "14.20", "8.90", "13.40", "12.10", "10.15"],
                day=13,
            )
        ),
        [],
    ),
    "monthly and yearly contract with one insurer": (
        pay(*monthly(["18.40"] * 11, day=2), *days("412.60", "2025-01-12", "2026-01-12")),
        [row("monthly", "18.40", 11), row("yearly", "412.60", 2)],
    ),
    "phone bill with one expensive month": (
        pay(*monthly(["39.99", "41.23", "39.99", "64.50", "39.99", "42.10", "39.99"], first=5)),
        [row("monthly", "39.99", 6)],
    ),
    "similar amounts on changing days": (
        pay(("2026-07-02", "60.00"), ("2026-08-08", "63.00"), ("2026-09-01", "58.00"), ("2026-10-06", "61.00")),
        [],
    ),
    "every five weeks": (pay(*days("30.00", "2026-08-14", "2026-09-18", "2026-10-23", "2026-11-27")), []),
    "weekly": (pay(*weekly(["4.00"] * 26)), []),
    "two missing months in a short series": (
        pay(*days("9.00", "2026-06-03", "2026-08-03", "2026-09-03", "2026-11-03")),
        [],
    ),
    "yearly with different amounts": (pay(("2025-04-02", "120.00"), ("2026-04-01", "140.00")), []),
    "same amount two years apart": (pay(*days("120.00", "2024-04-02", "2026-04-01")), []),
}


@pytest.mark.parametrize(("payments", "expected"), FOUND.values(), ids=FOUND.keys())
def test_detection(payments, expected):
    assert found(payments) == sorted(expected, key=str)


def test_short_months_while_running():
    payments = pay(*days("75.00", "2026-01-31", "2026-02-28", "2026-03-31"))
    assert found(payments, date(2026, 3, 31)) == [row("monthly", "75.00", 3)]


@pytest.mark.parametrize(
    ("reference", "running"),
    [(date(2026, 11, 13), True), (date(2026, 11, 14), False)],
)
def test_overdue_beyond_the_grace_ends_a_series(reference, running):
    # The next payment was due on 3 November
    assert bool(found(pay(*monthly(["7.99"] * 10)), reference)) is running


def test_price_change_is_reported_for_twelve_months():
    payments = pay(*monthly(["9.99"] * 2 + ["11.99"] * 9, day=12))
    (series,) = recurring.find_series(payments)
    assert recurring.recent_change(series, date(2027, 3, 11)) is not None
    assert recurring.recent_change(series, date(2027, 3, 12)) is None


def test_members_include_the_earlier_phase():
    (series,) = recurring.find_series(pay(*monthly(["5.00"] * 3), *monthly(["5.00"] * 4, first=8)))
    assert (len(series.members), len(series.run)) == (7, 4)


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("Stadtwerke Musterstadt", "  STADTWERKE   musterstadt "),
        ("Stadtwerke Musterstadt 4711000123", "Stadtwerke Musterstadt 4711000456"),
        ("Müller Versicherung AG", "MUELLER VERSICHERUNG AG."),
        ("Beispiel Mobil RE-2026/000017", "Beispiel Mobil"),
    ],
)
def test_same_payee(first, second):
    assert recurring.payee_key(first) == recurring.payee_key(second)


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("Stadtwerke Musterstadt", "Stadtwerke Beispielheim"),
        ("Muster Versicherung", "Muster Vermietung"),
        ("1&1", "O2"),
        ("Аптека", "Пекарня"),  # letters of other scripts are kept
    ],
)
def test_different_payees(first, second):
    assert recurring.payee_key(first) != recurring.payee_key(second)


@pytest.mark.parametrize(
    ("payee", "term"),
    [
        ("Stadtwerke Musterstadt 4711000123", "Stadtwerke Musterstadt"),
        ("REWE Markt GmbH", "REWE Markt GmbH"),
        ("4711000123 Verein", "4711000123 Verein"),
        ("Muster  Verein 4711000123", "Muster  Verein 4711000123"),
    ],
)
def test_search_term_is_part_of_the_payee(payee, term):
    assert recurring.search_term(payee) == term


@pytest.mark.parametrize(
    ("amount", "rhythm", "per_month"),
    [("100.00", 12, "8.33"), ("10.01", 2, "5.01"), ("30.00", 3, "10.00"), ("7.99", 1, "7.99")],
)
def test_amount_per_month(amount, rhythm, per_month):
    by_months = {r.months: r for r in recurring.RHYTHMS}
    assert str(recurring.monthly_amount(Decimal(amount), by_months[rhythm])) == per_month


def test_nothing():
    assert recurring.find_series([]) == []
    assert isinstance(recurring.find_series(pay(*monthly(["1.00"] * 3)))[0], Series)
