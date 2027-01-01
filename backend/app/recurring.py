"""Detection of recurring payments ("fixed costs"). Pure functions, no database and no clock.

Payments are grouped by account and payee (`payee_key`) and each group is handed to `find_series`.
Precision counts more than recall: when in doubt, nothing is reported.

A group is first tried as one series. If that is no regular series, it is divided step by step, by
mandate, by similar amount, by equal amount and last by day of the month, and each part is tried
again. Parts made this way must also keep to the same day of the month.

A series is the newest unbroken run of payments of a part: walking back from the latest payment,
every gap has to be one period (once two, for a missing payment). A longer gap ends the run, what
is older belongs to an earlier phase. A shorter gap means the part is not regular at all.
"""

from __future__ import annotations

import calendar
import re
import unicodedata
from collections.abc import Callable, Hashable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from itertools import pairwise
from statistics import median

from .text import UMLAUTS

# How far back payments are looked at: three years and a month, enough for yearly payments
HISTORY_MONTHS = 37
# How far back an account that was not fetched is still judged as of its latest transaction; beyond
# that, payments of an abandoned account are overdue like any other
STALE_ACCOUNT_DAYS = 60
# A word of a payee with at least this many digits is a reference number and is ignored
REFERENCE_DIGITS = 5


@dataclass(frozen=True)
class Rhythm:
    name: str
    months: int
    # How much a gap may differ from the period: weekends, holidays, short months
    gap_days: int
    # How long after the next due day a series still counts as running
    grace_days: int

    @property
    def days(self) -> float:
        return self.months * 30.44


RHYTHMS = (
    Rhythm("monthly", 1, gap_days=6, grace_days=10),
    Rhythm("two_months", 2, gap_days=9, grace_days=14),
    Rhythm("quarterly", 3, gap_days=12, grace_days=21),
    Rhythm("four_months", 4, gap_days=14, grace_days=25),
    Rhythm("half_year", 6, gap_days=18, grace_days=30),
    Rhythm("yearly", 12, gap_days=25, grace_days=45),
)
# Payments needed; half-yearly and yearly ones need fewer
MIN_PAYMENTS = 3
MIN_PAYMENTS_LONG = 2
LONG_MONTHS = 6
# One missing payment is only accepted in a series with at least this many payments
MIN_PAYMENTS_WITH_GAP = 4
# The average period may differ this much from the nominal one (up to every four months): five weeks are not a month
MEAN_DRIFT_DAYS = 4
# Where the day of the month has to be kept: distance to the same day one period later
DAY_TOLERANCE = 5
# With only two payments: largest difference of the gap to half a year or a year
PAIR_GAP_DAYS = 15
# With only two payments: amounts must be nearly the same
PAIR_AMOUNT_TOLERANCE = Decimal("0.02")
# Two payments cut out of a payee count only if no other payment to it has an amount this close
PAIR_ISOLATION = Decimal("0.25")
# A larger step between two prices is not taken for a price change
MAX_PRICE_STEP = Decimal("0.5")
MAX_PRICE_CHANGES = 3
# Half-yearly and yearly prices may change with every payment, by this much
MAX_LONG_STEP = Decimal("0.15")
# Payments at a new price for it to count as lasting (one is enough for half-yearly and yearly)
LASTING_PAYMENTS = 2
# Amounts that vary (a phone bill): largest distance from the median, and payments needed
VARIATION = Decimal("0.10")
MIN_VARIABLE_PAYMENTS = 4
# Varying amounts cut out of a payee must be at least this share of its payments: picking similar
# amounts out of many different ones would find bills that are none
MIN_VARIABLE_SHARE = 0.75
# Amounts this close to their neighbour belong to the same part when a payee is divided
SIMILAR_AMOUNT = Decimal("0.15")
# A price change is reported for this many months
PRICE_CHANGE_MONTHS = 12


@dataclass(frozen=True)
class Payment:
    id: int
    day: date  # booking date
    amount: Decimal  # positive
    mandate: str | None = None


@dataclass(frozen=True)
class PriceChange:
    before: Decimal
    now: Decimal
    since: date  # first payment at the new price


@dataclass(frozen=True)
class Series:
    rhythm: Rhythm
    # All payments of the part, oldest first, also those of an earlier phase
    members: tuple[Payment, ...]
    # The payments of the current run
    run: tuple[Payment, ...]
    price_change: PriceChange | None

    @property
    def last(self) -> Payment:
        return self.run[-1]


def payee_key(payee: str) -> str:
    """Payees that differ only in case, spacing, punctuation, umlaut spelling or reference numbers are one.

    Unlike `logos.normalize` this keeps letters of every script, which would otherwise all fall together.
    """
    text = unicodedata.normalize("NFC", payee)
    kept = " ".join(w for w in text.split() if not is_reference(w))
    words = re.findall(r"[^\W_]+", kept.casefold().translate(UMLAUTS))
    return " ".join(words) or " ".join(text.casefold().split())


def is_reference(word: str) -> bool:
    return sum(c.isdigit() for c in word) >= REFERENCE_DIGITS


def search_term(payee: str) -> str:
    """What to search for to find the payments of this payee: the name up to the first reference number."""
    words = payee.split()
    first = next((i for i, w in enumerate(words) if is_reference(w)), len(words))
    term = " ".join(words[:first])
    # The search looks for the text as it is, so keep the original spacing
    return term if term and term in payee else payee.strip()


def shift_months(day: date, months: int) -> date:
    """The same day `months` later (or earlier), at most the last day of that month."""
    index = day.year * 12 + day.month - 1 + months
    year, month = index // 12, index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def monthly_amount(amount: Decimal, rhythm: Rhythm) -> Decimal:
    return (amount / rhythm.months).quantize(Decimal("0.01"), ROUND_HALF_UP)


def is_running(series: Series, reference: date) -> bool:
    """The next payment is not overdue on `reference`."""
    due = shift_months(series.last.day, series.rhythm.months)
    return reference <= due + timedelta(days=series.rhythm.grace_days)


def recent_change(series: Series, reference: date) -> PriceChange | None:
    change = series.price_change
    if change is None or change.since <= shift_months(reference, -PRICE_CHANGE_MONTHS):
        return None
    return change


def _run(payments: Sequence[Payment], rhythm: Rhythm) -> tuple[list[Payment], list[int]] | None:
    """The newest run and the periods between its payments, None if the payments come too often."""
    run = [payments[-1]]
    periods: list[int] = []
    for earlier in reversed(payments[:-1]):
        gap = (run[-1].day - earlier.day).days
        if gap < rhythm.days - rhythm.gap_days:
            return None
        if gap <= rhythm.days + rhythm.gap_days:
            periods.append(1)
        elif abs(gap - 2 * rhythm.days) <= rhythm.gap_days and 2 not in periods:
            periods.append(2)
        else:
            break
        run.append(earlier)
    return run[::-1], periods[::-1]


def _same_days(run: Sequence[Payment], periods: Sequence[int], rhythm: Rhythm) -> bool:
    return all(
        abs((later.day - shift_months(earlier.day, n * rhythm.months)).days) <= DAY_TOLERANCE
        for (earlier, later), n in zip(pairwise(run), periods, strict=True)
    )


def _step(before: Decimal, after: Decimal) -> Decimal:
    return abs(after - before) / before


def _prices(run: Sequence[Payment], rhythm: Rhythm) -> list[list[Payment]] | None:
    """The run as stretches of equal amounts, None unless they look like prices that last."""
    plateaus: list[list[Payment]] = []
    for payment in run:
        if plateaus and plateaus[-1][-1].amount == payment.amount:
            plateaus[-1].append(payment)
        else:
            plateaus.append([payment])
    steps = [_step(a[0].amount, b[0].amount) for a, b in pairwise(plateaus)]
    if any(s > MAX_PRICE_STEP for s in steps):
        return None
    long = rhythm.months >= LONG_MONTHS
    if not long and len(steps) > MAX_PRICE_CHANGES:
        return None
    for i in range(1, len(plateaus) - 1):
        if len(plateaus[i]) < LASTING_PAYMENTS and not (long and max(steps[i - 1], steps[i]) <= MAX_LONG_STEP):
            return None
    return plateaus


def _price_change(plateaus: Sequence[Sequence[Payment]], rhythm: Rhythm) -> PriceChange | None:
    needed = 1 if rhythm.months >= LONG_MONTHS else LASTING_PAYMENTS
    for before, now in reversed(list(pairwise(plateaus))):
        if len(now) >= needed:
            return PriceChange(before[0].amount, now[0].amount, now[0].day)
    return None


def _series(payments: Sequence[Payment], payee: Sequence[Payment]) -> Series | None:
    """The payments, all or a part of those to the payee, as one series. None if they are not regular."""
    divided = len(payments) < len(payee)
    for rhythm in RHYTHMS:
        found = _run(payments, rhythm)
        if found is None:
            continue
        run, periods = found
        cut = len(run) < len(payments)
        needed = MIN_PAYMENTS_LONG if rhythm.months >= LONG_MONTHS else MIN_PAYMENTS
        # What is left of a longer history needs more than two payments to be no chance
        if len(run) < (MIN_PAYMENTS if cut else needed):
            continue
        if 2 in periods and len(run) < MIN_PAYMENTS_WITH_GAP:
            continue
        if rhythm.months < LONG_MONTHS:
            mean = (run[-1].day - run[0].day).days / sum(periods)
            if abs(mean - rhythm.days) > MEAN_DRIFT_DAYS:
                continue
        strict = divided or cut
        if strict and not _same_days(run, periods, rhythm):
            continue
        amounts = [p.amount for p in run]
        change = None
        if len(run) == 2:
            if _step(amounts[0], amounts[1]) > PAIR_AMOUNT_TOLERANCE:
                continue
            if abs((run[1].day - run[0].day).days - rhythm.days) > PAIR_GAP_DAYS:
                continue
            pair = {p.id for p in run}
            if divided and any(p.id not in pair and _step(amounts[1], p.amount) <= PAIR_ISOLATION for p in payee):
                continue
        elif (plateaus := _prices(run, rhythm)) is not None:
            change = _price_change(plateaus, rhythm)
        else:
            middle = median(amounts)
            if len(run) < MIN_VARIABLE_PAYMENTS or any(_step(middle, a) > VARIATION for a in amounts):
                continue
            if not _same_days(run, periods, rhythm):
                continue
            if divided and len(payments) < MIN_VARIABLE_SHARE * len(payee):
                continue
        return Series(rhythm, tuple(payments), tuple(run), change)
    return None


def _by_key(payments: Sequence[Payment], key: Callable[[Payment], Hashable]) -> list[list[Payment]]:
    parts: dict[Hashable, list[Payment]] = {}
    for payment in payments:
        parts.setdefault(key(payment), []).append(payment)
    return list(parts.values())


def _by_mandate(payments: Sequence[Payment]) -> list[list[Payment]]:
    return _by_key(payments, lambda p: p.mandate)


def _by_similar_amount(payments: Sequence[Payment]) -> list[list[Payment]]:
    part_of: dict[Decimal, int] = {}
    previous, part = None, 0
    for amount in sorted({p.amount for p in payments}):
        if previous is not None and _step(previous, amount) > SIMILAR_AMOUNT:
            part += 1
        part_of[amount] = part
        previous = amount
    return _by_key(payments, lambda p: part_of[p.amount])


def _by_amount(payments: Sequence[Payment]) -> list[list[Payment]]:
    return _by_key(payments, lambda p: p.amount)


def _by_day_of_month(payments: Sequence[Payment]) -> list[list[Payment]]:
    """Days close to each other belong together, also across the turn of the month. Payments
    booked on the same date go to different parts: two contracts with the same amount and day."""
    days = sorted({p.day.day for p in payments})
    part_of: dict[int, int] = {}
    part = 0
    for i, day in enumerate(days):
        if i and day - days[i - 1] > DAY_TOLERANCE:
            part += 1
        part_of[day] = part
    if part and days[0] + 31 - days[-1] <= DAY_TOLERANCE:
        part_of = {day: 0 if p == part else p for day, p in part_of.items()}
    seen: dict[date, int] = {}
    nth: dict[int, int] = {}
    for payment in payments:
        nth[payment.id] = seen.get(payment.day, 0)
        seen[payment.day] = nth[payment.id] + 1
    return _by_key(payments, lambda p: (part_of[p.day.day], nth[p.id]))


_DIVISIONS = (_by_mandate, _by_similar_amount, _by_amount, _by_day_of_month)


def find_series(payments: Sequence[Payment]) -> list[Series]:
    """The series among the payments to one payee from one account, running or ended."""
    ordered = sorted(payments, key=lambda p: (p.day, p.id))

    def search(part: list[Payment], step: int) -> list[Series]:
        series = _series(part, ordered)
        if series is not None:
            return [series]
        for i in range(step, len(_DIVISIONS)):
            parts = _DIVISIONS[i](part)
            if len(parts) > 1:
                return [s for p in parts for s in search(p, i)]
        return []

    return search(ordered, 0) if ordered else []
