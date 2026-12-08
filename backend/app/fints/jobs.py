"""Sync jobs with TAN approval.

A sync runs in its own thread because the bank may wait for input in between:
with app approval ("decoupled", e.g. ING, pushTAN 2.0) you confirm access in
the banking app, with other mechanisms (chipTAN, photoTAN, smsTAN) you type in
a TAN. On the first sync the user may also have to pick a TAN mechanism or a
TAN medium (e.g. which phone or TAN generator). The UI polls the job state and
submits the TAN or the choice when needed.

The FinTS dialog and the PIN only live in this thread's memory and are gone
after the sync. Jobs are therefore kept in the memory of the API process; the
API runs as exactly one uvicorn process (see Dockerfile).

Automatic fetches (see scheduler.py) use the same flow with `unattended=True`.
Nobody is there to answer, so such a job never waits: as soon as the bank wants
a TAN, an approval or a choice, it aborts with `AttentionRequired` and the
connection is paused until the user runs a manual sync.
"""

from __future__ import annotations

import base64
import logging
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any

from fints.client import FinTS3PinTanClient, NeedTANResponse
from fints.exceptions import (
    FinTSClientPINError,
    FinTSClientTemporaryAuthError,
    FinTSConnectionError,
    FinTSError,
    FinTSSCARequiredError,
)
from sqlalchemy import func, select

from .. import crypto
from ..config import get_settings
from ..db import SessionLocal
from ..i18n import date_text, get_locale, t, use_locale
from ..importers.common import normalize_iban
from ..importers.store import store_transactions
from ..models import Account, BankConnection, ImportBatch, Transaction, User
from . import autosync
from .autosync import AttentionRequired
from .convert import to_parsed

log = logging.getLogger(__name__)

# Without renewed strong customer authentication (SCA), banks only serve about
# 90 days of history under PSD2 (ING: "rückwirkend für 90 Tage"); older ranges
# may demand a TAN, which would pause an unattended sync. Default start dates
# never reach further back than this (a little margin below 90 days).
MAX_DAYS_WITHOUT_SCA = 89
# First sync of an account: this many days back, inside the window above
FIRST_SYNC_DAYS = MAX_DAYS_WITHOUT_SCA
# Later syncs overlap with the previous one so late bookings are not missed
OVERLAP_DAYS = 14
# Security function of one-step PIN mode. Banks such as ING use PIN-only FinTS
# and have no selectable TAN mechanisms; the second factor is handled in their
# online banking. It is stored as the "mechanism" so the connection counts as
# set up (a NULL mechanism means the user reset the choice).
ONE_STEP_MECHANISM = "999"
# Polling interval while waiting for app approval (seconds)
DECOUPLED_POLL_SECONDS = 3
# Finished jobs are forgotten after this time (seconds)
JOB_TTL_SECONDS = 30 * 60

# Replaceable in tests
client_factory: Callable[..., FinTS3PinTanClient] = FinTS3PinTanClient


# Resets everything the UI shows while waiting for input
_CLEARED: dict[str, Any] = {
    "challenge": None,
    "challenge_image": None,
    "challenge_hhduc": None,
    "choice_kind": None,
    "options": [],
}


class JobCancelled(Exception):
    pass


class JobFailed(Exception):
    pass


@dataclass
class SyncJob:
    id: str
    user_id: int
    connection_id: int
    # running → (need_choice | need_tan → running)* → done | error | cancelled
    # Language of the user who started the sync; messages are written in it
    locale: str = "de"
    # No user is present: never wait for a TAN, approval or choice
    unattended: bool = False
    state: str = "running"
    message: str = ""
    challenge: str | None = None
    challenge_image: str | None = None
    # Flicker code for chipTAN optical (HHD 1.4), shown as text for manual entry
    challenge_hhduc: str | None = None
    decoupled: bool = False
    # need_choice: "tan_mechanism" or "tan_medium", with options [{id, name, decoupled}]
    choice_kind: str | None = None
    options: list[dict] = field(default_factory=list)
    results: list[dict] = field(default_factory=list)
    # Accounts handled so far / to handle in total (0 until the account list is known)
    progress_done: int = 0
    progress_total: int = 0
    error: str | None = None
    updated: float = field(default_factory=time.monotonic)
    _tan: str | None = field(default=None, repr=False)
    _choice: str | None = field(default=None, repr=False)
    _tan_event: threading.Event = field(default_factory=threading.Event, repr=False)
    _cancel: threading.Event = field(default_factory=threading.Event, repr=False)
    _finished: threading.Event = field(default_factory=threading.Event, repr=False)

    def wait(self, timeout: float | None = None) -> bool:
        """Waits until the job thread is completely done (state and database are final)."""
        return self._finished.wait(timeout)

    @property
    def finished(self) -> bool:
        return self.state in ("done", "error", "cancelled")

    def set(self, **changes) -> None:
        with _lock:
            for k, v in changes.items():
                setattr(self, k, v)
            self.updated = time.monotonic()

    def submit_tan(self, tan: str) -> None:
        self._tan = tan
        self._tan_event.set()

    def submit_choice(self, option: str) -> None:
        self._choice = option
        self._tan_event.set()

    def cancel(self) -> None:
        self._cancel.set()
        self._tan_event.set()


_jobs: dict[str, SyncJob] = {}
_lock = threading.Lock()


def get_job(job_id: str, user_id: int) -> SyncJob | None:
    with _lock:
        job = _jobs.get(job_id)
    return job if job is not None and job.user_id == user_id else None


def _cleanup() -> None:
    now = time.monotonic()
    with _lock:
        for job_id in [j.id for j in _jobs.values() if j.finished and now - j.updated > JOB_TTL_SECONDS]:
            del _jobs[job_id]


def start_sync(
    connection: BankConnection, user: User, pin: str, start_date: date | None, unattended: bool = False
) -> SyncJob:
    _cleanup()
    with _lock:
        for other in _jobs.values():
            if other.connection_id == connection.id and not other.finished:
                raise JobFailed(t("fints.already_running"))
        job = SyncJob(
            id=secrets.token_urlsafe(16),
            user_id=user.id,
            connection_id=connection.id,
            locale=get_locale(),
            unattended=unattended,
            message=t("fints.connecting"),
        )
        _jobs[job.id] = job
    thread = threading.Thread(target=_run, args=(job, pin, start_date), name=f"fints-{job.id[:6]}", daemon=True)
    thread.start()
    return job


# --- Flow -----------------------------------------------------------------


def _run(job: SyncJob, pin: str, start_date: date | None) -> None:
    with use_locale(job.locale), SessionLocal() as db:
        connection = db.get(BankConnection, job.connection_id)
        try:
            if connection is None:
                raise JobFailed(t("fints.connection_not_found"))
            if job.unattended and not autosync.has_client_state(connection):
                # The first sync must be manual: the user picks the TAN mechanism and approves
                raise AttentionRequired(autosync.PAUSE_MANUAL_SYNC_REQUIRED, t("fints.attention.manual_sync_required"))
            _sync(db, job, connection, pin, start_date)
            now = datetime.now(UTC)
            connection.last_sync_at = now
            connection.last_error = None
            # A successful sync (manual or unattended) clears a pause and reschedules
            autosync.apply_success(connection, now)
            db.commit()
            job.set(state="done", message=t("fints.done"), **_CLEARED)
        except JobCancelled:
            db.rollback()
            job.set(state="cancelled", message=t("fints.cancelled"), **_CLEARED)
        except Exception as exc:
            db.rollback()
            text = _error_text(exc)
            if not isinstance(exc, (JobFailed, FinTSError, AttentionRequired)):
                log.exception("FinTS-Abruf fehlgeschlagen")
            if connection is not None:
                connection.last_error = text
                if job.unattended:
                    autosync.apply_failure(connection, exc)
                db.commit()
            job.set(state="error", error=text, message=t("fints.failed"), **_CLEARED)
        finally:
            job._finished.set()


def _error_text(exc: Exception) -> str:
    if isinstance(exc, AttentionRequired):
        return str(exc)
    if isinstance(exc, FinTSClientPINError):
        return t("fints.pin_rejected")
    if isinstance(exc, FinTSClientTemporaryAuthError):
        return t("fints.temporarily_locked")
    if isinstance(exc, FinTSSCARequiredError):
        return t("fints.sca_required")
    if isinstance(exc, FinTSConnectionError):
        return t("fints.connection_error", error=exc)
    if isinstance(exc, (JobFailed, crypto.SecretKeyMissing, ValueError)):
        return str(exc)
    return t("fints.error", error=exc)


def _sync(db, job: SyncJob, connection: BankConnection, pin: str, start_date: date | None) -> None:
    settings = get_settings()
    if not settings.fints_product_id:
        raise JobFailed(t("fints.product_id_missing"))
    user = db.get(User, job.user_id)

    state = crypto.decrypt(connection.client_state_enc) if connection.client_state_enc else None
    customer_id = crypto.decrypt(connection.customer_id_enc).decode() if connection.customer_id_enc else None
    client = client_factory(
        connection.bank_code,
        crypto.decrypt(connection.login_enc).decode(),
        pin,
        connection.server_url,
        customer_id=customer_id,
        product_id=settings.fints_product_id,
        from_data=state,
    )

    _choose_tan_mechanism(job, client, connection)
    _check_cancel(job)

    with client:
        if isinstance(client.init_tan_response, NeedTANResponse):
            _resolve(job, client, client.init_tan_response)
        job.set(state="running", message=t("fints.fetching_accounts"))
        sepa_accounts = _resolve(job, client, client.get_sepa_accounts())
        if not sepa_accounts:
            raise JobFailed(t("fints.no_accounts"))

        todo = [(sepa, iban) for sepa in sepa_accounts if (iban := normalize_iban(sepa.iban or ""))]
        job.set(progress_done=0, progress_total=len(todo))
        for sepa, iban in todo:
            _check_cancel(job)
            _sync_account(db, job, client, user, connection, sepa, iban, start_date)
            job.set(progress_done=job.progress_done + 1)

    # Remember system ID, bank parameters and TAN mechanism for the next sync (without the PIN)
    connection.client_state_enc = crypto.encrypt(client.deconstruct(including_private=True))


def _sync_account(
    db, job: SyncJob, client, user: User, connection: BankConnection, sepa, iban: str, start_date
) -> None:
    account, created = _find_or_create_account(db, user, connection, iban)
    if account is None:
        job.results.append({"iban": iban, "skipped": t("fints.foreign_account")})
        return
    since = start_date or _default_start(db, account)
    job.set(message=t("fints.fetching_transactions", account=account.name))
    raw = _resolve(job, client, client.get_transactions(sepa, since, date.today()))
    parsed = to_parsed(raw or [])
    batch = store_transactions(
        db,
        household_id=user.household_id,
        user_id=user.id,
        account=account,
        parsed=parsed,
        source="fints",
        filename=t("fints.import_name", date=date_text(since)),
    )
    _update_balance(job, client, sepa, account)
    db.flush()
    job.results.append(
        {
            "import_id": batch.id,
            "account_id": account.id,
            "account_name": account.name,
            "iban": iban,
            "account_created": created,
            "since": since.isoformat(),
            "rows_total": batch.rows_total,
            "rows_imported": batch.rows_imported,
            "rows_duplicate": batch.rows_duplicate,
            "rows_categorized": batch.rows_categorized,
        }
    )


def _choose_tan_mechanism(job: SyncJob, client, connection: BankConnection) -> None:
    """Selects the TAN mechanism and, if the bank requires one, the TAN medium.

    On the first sync of a connection, app approval is preferred when the bank
    offers exactly one such mechanism; otherwise the user picks. After the user
    reset the choice (stored client state, but no mechanism), they always pick.
    """
    reset = connection.client_state_enc is not None and connection.tan_mechanism is None
    if client.get_current_tan_mechanism() and not reset:
        return
    if not client.get_current_tan_mechanism():
        client.fetch_tan_mechanisms()
    mechanisms = client.get_tan_mechanisms()
    if len(mechanisms) > 1:
        decoupled = [f for f, p in mechanisms.items() if _is_decoupled(p)]
        if connection.tan_mechanism in mechanisms:
            chosen = connection.tan_mechanism
        elif len(decoupled) == 1 and not reset:
            chosen = decoupled[0]
        else:
            options = [
                {"id": f, "name": getattr(p, "name", None) or f, "decoupled": _is_decoupled(p)}
                for f, p in mechanisms.items()
            ]
            _no_ask_when_unattended(job)
            chosen = _ask(job, "tan_mechanism", t("fints.choose_mechanism"), options)
        client.set_tan_mechanism(chosen)
    current = client.get_current_tan_mechanism()
    if current in mechanisms:
        connection.tan_mechanism = current
        connection.tan_mechanism_name = getattr(mechanisms[current], "name", None) or current
    elif not mechanisms and current in (ONE_STEP_MECHANISM, None, ""):
        # One-step PIN mode (e.g. ING): nothing to choose, remember that the setup is done
        connection.tan_mechanism = ONE_STEP_MECHANISM
        connection.tan_mechanism_name = None

    if reset:
        client.selected_tan_medium = None
    if client.selected_tan_medium is None and client.is_tan_media_required():
        _usage, media = client.get_tan_media()
        names = [m for m in (getattr(m, "tan_medium_name", None) for m in media) if m]
        if len(names) > 1:
            options = [{"id": n, "name": n, "decoupled": False} for n in names]
            _no_ask_when_unattended(job)
            chosen = _ask(job, "tan_medium", t("fints.choose_medium"), options)
            medium = next(m for m in media if getattr(m, "tan_medium_name", None) == chosen)
            client.set_tan_medium(medium)
        elif media:
            client.set_tan_medium(media[0])
        else:
            client.selected_tan_medium = ""


def _is_decoupled(params) -> bool:
    return getattr(params, "decoupled_max_poll_number", None) is not None


def _no_ask_when_unattended(job: SyncJob) -> None:
    if job.unattended:
        raise AttentionRequired(autosync.PAUSE_TAN_REQUIRED, t("fints.attention.tan_required"))


def _ask(job: SyncJob, kind: str, message: str, options: list[dict]) -> str:
    """Waits until the user picks one of the options in the UI."""
    job._tan_event.clear()
    job._choice = None
    job.set(state="need_choice", choice_kind=kind, options=options, message=message)
    if not job._tan_event.wait(get_settings().fints_tan_timeout):
        raise JobFailed("Keine Auswahl getroffen, der Abruf wurde abgebrochen")
    _check_cancel(job)
    choice, job._choice = job._choice, None
    if choice is None or choice not in {o["id"] for o in options}:
        raise JobFailed(t("fints.invalid_choice"))
    job.set(state="running", message=t("fints.connecting"), **_CLEARED)
    return choice


def _resolve(job: SyncJob, client, response):
    """Waits until the bank answers a request without asking for another TAN."""
    deadline = time.monotonic() + get_settings().fints_tan_timeout
    poll_seconds = DECOUPLED_POLL_SECONDS
    while isinstance(response, NeedTANResponse):
        # Unattended: do not poll for the approval, an unanswered push would only pile up
        _no_ask_when_unattended(job)
        image = None
        if getattr(response, "challenge_matrix", None):
            mime, data = response.challenge_matrix
            image = f"data:{mime};base64,{base64.b64encode(data).decode()}"
        job.set(
            state="need_tan",
            decoupled=bool(response.decoupled),
            challenge=response.challenge or None,
            challenge_image=image,
            challenge_hhduc=getattr(response, "challenge_hhduc", None) or None,
            message=t("fints.approve_in_app") if response.decoupled else t("fints.enter_tan"),
        )
        if response.decoupled:
            while True:
                _wait(job, poll_seconds, deadline)
                result = client.send_tan(response, "")
                if not (isinstance(result, NeedTANResponse) and result.decoupled):
                    break
            response = result
        else:
            job._tan_event.clear()
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not job._tan_event.wait(remaining):
                raise JobFailed(t("fints.no_tan"))
            _check_cancel(job)
            tan, job._tan = job._tan or "", None
            job.set(state="running", message=t("fints.checking_tan"), **_CLEARED)
            response = client.send_tan(response, tan)
    if job.state == "need_tan":
        job.set(state="running", message=t("fints.approved"), **_CLEARED)
    return response


def _wait(job: SyncJob, seconds: float, deadline: float) -> None:
    if time.monotonic() + seconds > deadline:
        raise JobFailed(t("fints.no_approval"))
    if job._cancel.wait(seconds):
        raise JobCancelled()


def _check_cancel(job: SyncJob) -> None:
    if job._cancel.is_set():
        raise JobCancelled()


def _find_or_create_account(db, user: User, connection: BankConnection, iban: str) -> tuple[Account | None, bool]:
    from ..deps import visible_accounts_query

    account = db.scalar(select(Account).where(Account.household_id == user.household_id, Account.iban == iban))
    if account is not None:
        if db.scalar(visible_accounts_query(user).where(Account.id == account.id)) is None:
            return None, False
        if account.bank_connection_id is None:
            account.bank_connection_id = connection.id
        return account, False
    account = Account(
        household_id=user.household_id,
        name=f"{connection.name} {iban[-4:]}",
        iban=iban,
        bank=connection.name,
        bank_connection_id=connection.id,
        members=[user],
    )
    db.add(account)
    db.flush()
    from ..transfers import redetect

    redetect(db, user.household_id)  # earlier transactions may point to the new account
    return account, True


def _default_start(db, account: Account) -> date:
    """Start of an automatic range: just before the last sync, never beyond the SCA-free window.

    Based on the later of the last FinTS booking and the last FinTS import batch
    (a batch exists after every sync, even without new rows), so quiet accounts
    do not reach back further and further.
    """
    last_booking = db.scalar(
        select(func.max(Transaction.booking_date))
        .join(ImportBatch, ImportBatch.id == Transaction.import_id)
        .where(Transaction.account_id == account.id, ImportBatch.source == "fints")
    )
    last_batch = db.scalar(
        select(func.max(ImportBatch.created_at)).where(
            ImportBatch.account_id == account.id, ImportBatch.source == "fints"
        )
    )
    candidates = [d for d in (last_booking, last_batch.date() if last_batch else None) if d is not None]
    today = date.today()
    start = max(candidates) - timedelta(days=OVERLAP_DAYS) if candidates else today - timedelta(days=FIRST_SYNC_DAYS)
    return max(start, today - timedelta(days=MAX_DAYS_WITHOUT_SCA))


def _update_balance(job: SyncJob, client, sepa, account: Account) -> None:
    """Balance reported by the bank. If fetching it fails, the old balance is kept."""
    try:
        balance = _resolve(job, client, client.get_balance(sepa))
    except (JobCancelled, JobFailed):
        raise
    except Exception:
        # Log the internal account ID, never the IBAN
        log.warning("Kontostand für Konto %s nicht abrufbar", account.id, exc_info=True)
        return
    if balance is None or getattr(balance, "amount", None) is None:
        return
    amount = getattr(balance.amount, "amount", balance.amount)
    account.bank_balance = amount
    account.bank_balance_date = getattr(balance, "date", None) or date.today()
