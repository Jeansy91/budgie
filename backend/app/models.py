"""Budgie data model.

A household groups users, accounts, categories and rules. Several users
share one household; each account can be visible to all users or only to
selected members.
"""

from __future__ import annotations

import enum
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Column,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Table,
    Text,
    UniqueConstraint,
    false,
    func,
    true,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class CategoryKind(str, enum.Enum):
    expense = "expense"
    income = "income"
    transfer = "transfer"  # transfers count as neither income nor expense


class CategorySource(str, enum.Enum):
    """Where the category of a transaction came from."""

    manual = "manual"
    rule = "rule"
    model = "model"  # local classifier (scikit-learn)
    llm = "llm"  # local language model via Ollama
    transfer = "transfer"  # detected transfer between own accounts (counterparty IBAN)
    # The member name hides str.split, which is never used on these values
    split = "split"  # type: ignore[assignment]  # divided into shares by the user, see app/splits.py


class ReceiptStatus(str, enum.Enum):
    """What could be read from an uploaded receipt."""

    parsed = "parsed"  # text was read (possibly without recognized items)
    no_text = "no_text"  # no text: a scan or a photo without readable text
    unreadable = "unreadable"  # broken or password protected PDF
    image = "image"  # photo, only attached (not read)


class ReceiptReadBy(str, enum.Enum):
    """How the text of a receipt was read."""

    text = "text"  # text layer of a PDF
    ocr = "ocr"  # text recognition on a photo or scan (also if it found nothing)


class BudgetShift(str, enum.Enum):
    """Manual override of a transaction's budget month (NULL = automatic)."""

    next = "next"  # counts towards the following month
    same = "same"  # counts towards the booking month


class BudgetPeriod(str, enum.Enum):
    """What the amount of a budget is for."""

    month = "month"
    year = "year"  # the calendar year


class ChallengePurpose(str, enum.Enum):
    """Which step a short-lived sign-in challenge belongs to."""

    login_second_factor = "login_second_factor"
    passkey_login = "passkey_login"
    passkey_register = "passkey_register"


class RuleField(str, enum.Enum):
    payee = "payee"  # counterparty, any direction
    recipient = "recipient"  # counterparty, outgoing only (amount < 0)
    sender = "sender"  # counterparty, incoming only (amount > 0)
    purpose = "purpose"
    any = "any"  # payee or purpose


class RuleMatch(str, enum.Enum):
    contains = "contains"
    equals = "equals"
    starts_with = "starts_with"
    regex = "regex"


def _enum(e: type[enum.Enum], name: str) -> Enum:
    return Enum(e, name=name, values_callable=lambda x: [m.value for m in x])


class Household(Base):
    __tablename__ = "households"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    household_id: Mapped[int] = mapped_column(ForeignKey("households.id", ondelete="CASCADE"), index=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    display_name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(255))
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    # UI language ("de", "en"); NULL = follow the browser
    language: Mapped[str | None] = mapped_column(String(5))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # TOTP secret, encrypted (app/crypto.py). Without totp_enabled_at the setup is not finished.
    totp_secret_enc: Mapped[str | None] = mapped_column(Text)
    totp_enabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Time step of the last accepted code; each code works once
    totp_last_step: Mapped[int | None] = mapped_column(BigInteger)
    second_factor_failures: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    second_factor_locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Random WebAuthn user handle, created with the first passkey
    webauthn_id: Mapped[bytes | None] = mapped_column(LargeBinary, unique=True)

    household: Mapped[Household] = relationship()


class RecoveryCode(Base):
    """One-time code replacing a TOTP code. Only its hash is stored."""

    __tablename__ = "recovery_codes"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    code_hash: Mapped[str] = mapped_column(String(64))


class Passkey(Base):
    """A WebAuthn credential that signs its user in."""

    __tablename__ = "passkeys"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    credential_id: Mapped[bytes] = mapped_column(LargeBinary, unique=True)
    public_key: Mapped[bytes] = mapped_column(LargeBinary)
    sign_count: Mapped[int] = mapped_column(BigInteger)
    transports: Mapped[list[str] | None] = mapped_column(JSON(none_as_null=True))
    # Host name the passkey was created for; it does not work on another one
    rp_id: Mapped[str] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuthChallenge(Base):
    """State between two steps of a sign-in or passkey registration, see app/challenges.py."""

    __tablename__ = "auth_challenges"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    purpose: Mapped[ChallengePurpose] = mapped_column(_enum(ChallengePurpose, "challenge_purpose"))
    challenge: Mapped[bytes | None] = mapped_column(LargeBinary)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class UserSession(Base):
    """A user login session. Only the hash of the token is stored."""

    __tablename__ = "user_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship()


account_members = Table(
    "account_members",
    Base.metadata,
    Column("account_id", ForeignKey("accounts.id", ondelete="CASCADE"), primary_key=True),
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
)


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (UniqueConstraint("household_id", "iban"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    household_id: Mapped[int] = mapped_column(ForeignKey("households.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    iban: Mapped[str | None] = mapped_column(String(34))
    bank: Mapped[str] = mapped_column(String(100), default="ING")
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    # True: every user of the household sees the account. False: only its members.
    shared: Mapped[bool] = mapped_column(Boolean, default=True)
    # Holds cash payments; manual transactions without an account go here
    is_cash: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # FinTS: the bank connection used to sync this account, and the balance it reported
    bank_connection_id: Mapped[int | None] = mapped_column(
        ForeignKey("bank_connections.id", ondelete="SET NULL"), index=True
    )
    bank_balance: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    bank_balance_date: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    members: Mapped[list[User]] = relationship(secondary=account_members)


class BankConnection(Base):
    """A user's FinTS login, e.g. their online banking access.

    The login name and the state cached by python-fints (system ID, bank and
    user parameters, selected TAN mechanism) are stored encrypted in the
    database, see app/crypto.py. By default the PIN is never stored; it is
    entered for every sync. Only if the user opts into automatic fetching is the
    PIN stored encrypted (`pin_enc`), and it is deleted again when they turn it
    off or the bank rejects it.
    """

    __tablename__ = "bank_connections"

    id: Mapped[int] = mapped_column(primary_key=True)
    household_id: Mapped[int] = mapped_column(ForeignKey("households.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    bank_code: Mapped[str] = mapped_column(String(8))
    server_url: Mapped[str] = mapped_column(String(255))
    login_enc: Mapped[str] = mapped_column(Text)
    customer_id_enc: Mapped[str | None] = mapped_column(Text)
    # Last four characters of the login name, to tell connections apart
    login_hint: Mapped[str] = mapped_column(String(8), default="")
    client_state_enc: Mapped[str | None] = mapped_column(Text)
    tan_mechanism: Mapped[str | None] = mapped_column(String(10))
    tan_mechanism_name: Mapped[str | None] = mapped_column(String(100))
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    # Automatic fetching (opt-in), see app/fints/autosync.py
    pin_enc: Mapped[str | None] = mapped_column(Text)
    auto_sync_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    auto_sync_interval_hours: Mapped[int] = mapped_column(Integer, default=12, server_default="12")
    next_auto_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Machine code: "tan_required", "pin_rejected", "locked", "manual_sync_required"
    auto_sync_paused_reason: Mapped[str | None] = mapped_column(Text)
    auto_sync_failures: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    accounts: Mapped[list[Account]] = relationship(order_by="Account.id")

    @property
    def has_stored_pin(self) -> bool:
        return self.pin_enc is not None

    @property
    def auto_sync_ready(self) -> bool:
        """A manual sync stored the bank settings, so unattended fetches can run."""
        return self.client_state_enc is not None and self.tan_mechanism is not None


class Category(Base):
    """Main categories and subcategories. A main category has parent_id = NULL."""

    __tablename__ = "categories"
    __table_args__ = (UniqueConstraint("household_id", "parent_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    household_id: Mapped[int] = mapped_column(ForeignKey("households.id", ondelete="CASCADE"), index=True)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    kind: Mapped[CategoryKind] = mapped_column(_enum(CategoryKind, "category_kind"), default=CategoryKind.expense)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    # Key of a default category (see app/seed.py), e.g. "groceries.supermarket". Its name is
    # shown in the user's language. NULL for categories the user created or renamed.
    default_key: Mapped[str | None] = mapped_column(String(50))

    parent: Mapped[Category | None] = relationship(remote_side=[id], back_populates="children")
    children: Mapped[list[Category]] = relationship(
        back_populates="parent", order_by="Category.sort_order", cascade="all, delete-orphan"
    )


class ImportBatch(Base):
    __tablename__ = "imports"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    source: Mapped[str] = mapped_column(String(20), default="ing_csv")
    filename: Mapped[str | None] = mapped_column(String(255))
    rows_total: Mapped[int] = mapped_column(Integer, default=0)
    rows_imported: Mapped[int] = mapped_column(Integer, default=0)
    rows_duplicate: Mapped[int] = mapped_column(Integer, default=0)
    rows_categorized: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CsvProfile(Base):
    """A saved column assignment for CSV exports of a bank without a built-in layout.

    Recognized by the header row of the file (`signature`), see app/importers/bank_csv.py.
    """

    __tablename__ = "csv_profiles"
    __table_args__ = (UniqueConstraint("household_id", "signature"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    household_id: Mapped[int] = mapped_column(ForeignKey("households.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    signature: Mapped[str] = mapped_column(String(64))
    # delimiter, header_row, columns (field → index), date_format, decimal
    mapping: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Rule(Base):
    """A fixed assignment, e.g. payee contains "REWE" → Lebensmittel › Supermarkt."""

    __tablename__ = "rules"

    id: Mapped[int] = mapped_column(primary_key=True)
    household_id: Mapped[int] = mapped_column(ForeignKey("households.id", ondelete="CASCADE"), index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"))
    field: Mapped[RuleField] = mapped_column(_enum(RuleField, "rule_field"), default=RuleField.payee)
    match_type: Mapped[RuleMatch] = mapped_column(_enum(RuleMatch, "rule_match"), default=RuleMatch.contains)
    pattern: Mapped[str] = mapped_column(String(255))
    # Higher priority wins; on a tie, the older rule wins
    priority: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    category: Mapped[Category] = relationship()


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (UniqueConstraint("account_id", "dedup_hash"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    booking_date: Mapped[date] = mapped_column(Date, index=True)
    value_date: Mapped[date | None] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    payee: Mapped[str] = mapped_column(String(255), default="")
    booking_text: Mapped[str] = mapped_column(String(100), default="")
    purpose: Mapped[str] = mapped_column(Text, default="")
    balance_after: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    note: Mapped[str] = mapped_column(Text, default="")
    # User-defined display name; payee/purpose stay exactly as delivered by the bank
    custom_name: Mapped[str | None] = mapped_column(String(255))

    # SEPA details of the counterparty, as far as the source delivers them.
    # FinTS (MT940/camt) usually does; the ING CSV export does not.
    counterparty_iban: Mapped[str | None] = mapped_column(String(34))
    counterparty_bic: Mapped[str | None] = mapped_column(String(11))
    mandate_id: Mapped[str | None] = mapped_column(String(35))
    creditor_id: Mapped[str | None] = mapped_column(String(35))
    end_to_end_ref: Mapped[str | None] = mapped_column(String(35))

    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), index=True)
    category_source: Mapped[CategorySource | None] = mapped_column(_enum(CategorySource, "category_source"))
    rule_id: Mapped[int | None] = mapped_column(ForeignKey("rules.id", ondelete="SET NULL"))
    # Classifier confidence (0–1) when the category was assigned by the AI
    category_confidence: Mapped[float | None] = mapped_column(Float)
    # AI suggestion when it was not confident enough to assign the category
    suggested_category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"))
    suggestion_confidence: Mapped[float | None] = mapped_column(Float)

    # Budget month: the date that decides where the transaction counts in the
    # overview and monthly totals. Usually equal to the booking date; a salary
    # paid at the end of a month is moved to the first of the following month
    # (see app/budget_month.py).
    budget_date: Mapped[date] = mapped_column(
        Date, index=True, default=lambda ctx: ctx.get_current_parameters()["booking_date"]
    )
    budget_shift: Mapped[BudgetShift | None] = mapped_column(_enum(BudgetShift, "budget_shift"))

    import_id: Mapped[int | None] = mapped_column(ForeignKey("imports.id", ondelete="SET NULL"))
    # Entered by hand (e.g. a cash payment); only these can be edited and deleted
    is_manual: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # Fingerprint of the transaction, used to detect duplicate imports
    dedup_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    account: Mapped[Account] = relationship()
    category: Mapped[Category | None] = relationship(foreign_keys=[category_id])
    rule: Mapped[Rule | None] = relationship()
    import_batch: Mapped[ImportBatch | None] = relationship()
    # Shares of a split transaction, empty otherwise
    splits: Mapped[list[TransactionSplit]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="TransactionSplit.position"
    )


class HiddenRecurring(Base):
    """A series of recurring payments hidden by the household: any series containing the transaction,
    see app/recurring_report.py."""

    __tablename__ = "hidden_recurring"

    transaction_id: Mapped[int] = mapped_column(ForeignKey("transactions.id", ondelete="CASCADE"), primary_key=True)


class TransactionSplit(Base):
    """One share of a split transaction. The shares add up to the transaction amount."""

    __tablename__ = "transaction_splits"

    id: Mapped[int] = mapped_column(primary_key=True)
    transaction_id: Mapped[int] = mapped_column(ForeignKey("transactions.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    # NULL only after the category was deleted
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), index=True)
    # Signed like the transaction
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    description: Mapped[str] = mapped_column(String(255), default="")


class Receipt(Base):
    """A file attached to a transaction. It is stored in the database, so one backup covers everything."""

    __tablename__ = "receipts"

    id: Mapped[int] = mapped_column(primary_key=True)
    transaction_id: Mapped[int] = mapped_column(ForeignKey("transactions.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    # Detected from the content, never taken from the client
    content_type: Mapped[str] = mapped_column(String(50))
    size: Mapped[int] = mapped_column(Integer)
    status: Mapped[ReceiptStatus] = mapped_column(_enum(ReceiptStatus, "receipt_status"))
    # NULL: nothing has read the file (yet)
    read_by: Mapped[ReceiptReadBy | None] = mapped_column(_enum(ReceiptReadBy, "receipt_read_by"))
    merchant: Mapped[str | None] = mapped_column(String(100))
    receipt_date: Mapped[date | None] = mapped_column(Date)
    # Signed like the transaction
    total: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    applied: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Only loaded when the file itself is requested
    data: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)

    items: Mapped[list[ReceiptItem]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="ReceiptItem.position"
    )


class ReceiptItem(Base):
    __tablename__ = "receipt_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    receipt_id: Mapped[int] = mapped_column(ForeignKey("receipts.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    name: Mapped[str] = mapped_column(String(255))
    # Casefolded name with collapsed whitespace, to find the category used for the same article before
    name_key: Mapped[str] = mapped_column(Text, index=True)
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    # Signed like the transaction
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    # Set when the receipt is applied; before that, categories are only proposed
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), index=True)


class ClassifierModel(Base):
    """A household's trained classifier (scikit-learn, serialized).

    Only the most recent model is kept.
    """

    __tablename__ = "classifier_models"

    id: Mapped[int] = mapped_column(primary_key=True)
    household_id: Mapped[int] = mapped_column(ForeignKey("households.id", ondelete="CASCADE"), index=True)
    samples: Mapped[int] = mapped_column(Integer, default=0)  # own examples (manual + rules)
    corrections: Mapped[int] = mapped_column(Integer, default=0)  # of which assigned manually
    classes: Mapped[int] = mapped_column(Integer, default=0)
    accuracy: Mapped[float | None] = mapped_column(Float)  # cross-validated on manual assignments
    blob: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class BudgetSettings(Base):
    """Household budget month settings (assign salary to the following month)."""

    __tablename__ = "budget_settings"

    household_id: Mapped[int] = mapped_column(ForeignKey("households.id", ondelete="CASCADE"), primary_key=True)
    salary_shift_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    # Income received in the last n days of a month counts towards the following month
    salary_shift_days: Mapped[int] = mapped_column(Integer, default=7)
    # Categories treated as salary (main categories or subcategories)
    salary_category_ids: Mapped[list[int]] = mapped_column(ARRAY(Integer), default=list)
    # Payers whose payments count as salary (case-insensitive "contains")
    salary_payees: Mapped[list[str]] = mapped_column(ARRAY(String(255)), default=list)
    # Detect salary without a category: booking text "Gehalt/Rente" or a
    # recurring payment from the same payer at the end of the month
    salary_auto_detect: Mapped[bool] = mapped_column(Boolean, default=True)


class TransferSettings(Base):
    """Household settings for transfers between own accounts."""

    __tablename__ = "transfer_settings"

    household_id: Mapped[int] = mapped_column(ForeignKey("households.id", ondelete="CASCADE"), primary_key=True)
    # Detect transfers automatically by the counterparty IBAN
    auto_detect: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    # Own accounts that are not tracked in Budgie: [{"name": ..., "iban": <normalized IBAN>}]
    extra_accounts: Mapped[list[dict[str, str]]] = mapped_column(JSON, default=list, server_default="[]")


class OrderLinkMethod(str, enum.Enum):
    """How a transaction was linked to a merchant order."""

    order_number = "order_number"  # the order number appears in payee or purpose
    amount = "amount"  # amount and date fit
    manual = "manual"  # chosen by the user


class OrderLinkStatus(str, enum.Enum):
    confirmed = "confirmed"
    suggested = "suggested"  # waiting for the user to confirm or reject
    rejected = "rejected"  # kept so the pair is never suggested again


class MerchantAccount(Base):
    """A shop account whose order history is imported: Amazon orders or PayPal payments (`kind`)."""

    __tablename__ = "merchant_accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    household_id: Mapped[int] = mapped_column(ForeignKey("households.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20), default="amazon")
    name: Mapped[str] = mapped_column(String(100))
    # Case-insensitive regex matched against payee and purpose of a transaction
    match_pattern: Mapped[str] = mapped_column(String(255), default="amazon|amzn")
    last_import_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    orders: Mapped[list[MerchantOrder]] = relationship(
        back_populates="merchant", cascade="all, delete-orphan", passive_deletes=True
    )


class MerchantOrder(Base):
    """An imported order or PayPal payment. Addresses, buyer names and tracking numbers are deliberately not stored."""

    __tablename__ = "merchant_orders"
    __table_args__ = (UniqueConstraint("merchant_account_id", "order_number"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_account_id: Mapped[int] = mapped_column(ForeignKey("merchant_accounts.id", ondelete="CASCADE"), index=True)
    order_number: Mapped[str] = mapped_column(String(40))
    order_date: Mapped[date] = mapped_column(Date)
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    status: Mapped[str] = mapped_column(String(100), default="")
    payment_method: Mapped[str] = mapped_column(String(100), default="")
    refunded: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    # PayPal: the merchant that was actually paid, and the reference printed on the bank statement
    counterparty: Mapped[str | None] = mapped_column(String(200))
    bank_reference: Mapped[str | None] = mapped_column(String(40))

    merchant: Mapped[MerchantAccount] = relationship(back_populates="orders")
    items: Mapped[list[MerchantOrderItem]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="MerchantOrderItem.position",
    )


class MerchantOrderItem(Base):
    __tablename__ = "merchant_order_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("merchant_orders.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    name: Mapped[str] = mapped_column(Text)
    asin: Mapped[str | None] = mapped_column(String(20))
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    # Line total including tax
    amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    ship_date: Mapped[date | None] = mapped_column(Date)

    order: Mapped[MerchantOrder] = relationship(back_populates="items")


class TransactionOrderLink(Base):
    __tablename__ = "transaction_order_links"
    __table_args__ = (UniqueConstraint("transaction_id", "order_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    transaction_id: Mapped[int] = mapped_column(ForeignKey("transactions.id", ondelete="CASCADE"), index=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("merchant_orders.id", ondelete="CASCADE"), index=True)
    method: Mapped[OrderLinkMethod] = mapped_column(_enum(OrderLinkMethod, "order_link_method"))
    status: Mapped[OrderLinkStatus] = mapped_column(_enum(OrderLinkStatus, "order_link_status"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    order: Mapped[MerchantOrder] = relationship()


class PayeeLogo(Base):
    """A household's own logo for the payees whose name contains `pattern`."""

    __tablename__ = "payee_logos"
    __table_args__ = (UniqueConstraint("household_id", "pattern"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    household_id: Mapped[int] = mapped_column(ForeignKey("households.id", ondelete="CASCADE"), index=True)
    # Normalized phrase (app/logos/normalize.py), matched as whole words
    pattern: Mapped[str] = mapped_column(String(200))
    image: Mapped[bytes] = mapped_column(LargeBinary)  # PNG checked by app/logos/images.py
    source_host: Mapped[str | None] = mapped_column(String(253))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Budget(Base):
    """A monthly or yearly budget of a category from `valid_from` on, see app/budgets.py."""

    __tablename__ = "budgets"
    __table_args__ = (UniqueConstraint("category_id", "valid_from"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"), index=True)
    # Always the first day of a month
    valid_from: Mapped[date] = mapped_column(Date)
    # NULL ends the budget from this month on
    amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    period: Mapped[BudgetPeriod] = mapped_column(
        _enum(BudgetPeriod, "budget_period"), default=BudgetPeriod.month, server_default=BudgetPeriod.month.value
    )
    # What is left or overspent moves to the next month (monthly budgets only)
    carry_over: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
