from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, model_validator

from .i18n import category_name, t
from .models import (
    BudgetPeriod,
    BudgetShift,
    Category,
    CategoryKind,
    CategorySource,
    ReceiptReadBy,
    ReceiptStatus,
    RuleField,
    RuleMatch,
)


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Users ----------------------------------------------------------------


class SetupIn(BaseModel):
    household_name: str = Field("Unser Haushalt", min_length=1, max_length=100)
    username: str = Field(min_length=2, max_length=50, pattern=r"^[A-Za-z0-9._-]+$")
    display_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=8, max_length=200)


class LoginIn(BaseModel):
    username: str
    password: str


class UserIn(BaseModel):
    username: str = Field(min_length=2, max_length=50, pattern=r"^[A-Za-z0-9._-]+$")
    display_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=8, max_length=200)
    is_admin: bool = False


class PasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=200)


class UserBase(ORM):
    id: int
    username: str
    display_name: str
    is_admin: bool


class UserOut(UserBase):
    # True: TOTP is on or there is at least one passkey
    protected: bool = False


class MeOut(UserBase):
    household_name: str
    # UI language; None = follow the browser
    language: Literal["de", "en"] | None = None


class MePatch(BaseModel):
    language: Literal["de", "en"] | None


class SetupStatus(BaseModel):
    needs_setup: bool
    # At least one passkey exists on this server
    passkey_login: bool


class LoginOut(BaseModel):
    second_factor_required: bool
    me: MeOut | None


class CodeIn(BaseModel):
    code: str = Field(max_length=100)


class PasswordConfirmIn(BaseModel):
    password: str


class CredentialIn(BaseModel):
    # JSON form of a PublicKeyCredential, verified by app/passkeys.py
    credential: dict[str, Any]


class PasskeyIn(CredentialIn):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class PasskeyOut(ORM):
    id: int
    name: str
    created_at: datetime
    last_used_at: datetime | None


class SecurityOut(BaseModel):
    totp_available: bool
    totp_enabled: bool
    recovery_codes_left: int
    passkeys: list[PasskeyOut]


class TotpSetupOut(BaseModel):
    secret: str
    uri: str
    qr_svg: str


class RecoveryCodesOut(BaseModel):
    recovery_codes: list[str]


# --- Accounts -------------------------------------------------------------


class AccountIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    iban: str | None = Field(None, max_length=42)
    bank: str = "ING"
    shared: bool = True
    member_ids: list[int] = []


class AccountPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    shared: bool | None = None
    member_ids: list[int] | None = None


class AccountOut(ORM):
    id: int
    name: str
    iban: str | None
    bank: str
    currency: str
    shared: bool
    is_cash: bool
    member_ids: list[int] = []
    balance: Decimal | None = None
    transaction_count: int = 0
    bank_connection_id: int | None = None


# --- Categories -----------------------------------------------------------


class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    parent_id: int | None = None
    kind: CategoryKind = CategoryKind.expense


class CategoryPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    kind: CategoryKind | None = None
    sort_order: int | None = None
    # Moves a subcategory under this main category
    parent_id: int | None = None


class CategoryMerge(BaseModel):
    target_id: int


class CategoryOut(ORM):
    id: int
    # Default categories in the request language, see app/seed.py
    name: str
    parent_id: int | None
    kind: CategoryKind
    sort_order: int
    children: list["CategoryOut"] = []

    @model_validator(mode="before")
    @classmethod
    def _localize(cls, data):
        if isinstance(data, Category):
            return {
                "id": data.id,
                "name": category_name(data),
                "parent_id": data.parent_id,
                "kind": data.kind,
                "sort_order": data.sort_order,
                "children": list(data.children) if data.parent_id is None else [],
            }
        return data


# --- Rules ----------------------------------------------------------------


class RuleIn(BaseModel):
    category_id: int
    field: RuleField = RuleField.payee
    match_type: RuleMatch = RuleMatch.contains
    pattern: str = Field(min_length=1, max_length=255)
    priority: int = 0
    active: bool = True


class RulePatch(BaseModel):
    category_id: int | None = None
    field: RuleField | None = None
    match_type: RuleMatch | None = None
    pattern: str | None = Field(None, min_length=1, max_length=255)
    priority: int | None = None
    active: bool | None = None


class RuleOut(ORM):
    id: int
    category_id: int
    field: RuleField
    match_type: RuleMatch
    pattern: str
    priority: int
    active: bool
    match_count: int = 0


class ApplyRulesIn(BaseModel):
    overwrite_rule_results: bool = False


class ApplyRulesOut(BaseModel):
    changed: int


# --- Transactions ---------------------------------------------------------


class ShareOut(ORM):
    """One part of a split transaction."""

    # None only after the category was deleted
    category_id: int | None
    amount: Decimal
    description: str


class ShareIn(BaseModel):
    category_id: int | None = None
    amount: Decimal
    description: str = Field("", max_length=255)


class SplitsIn(BaseModel):
    splits: list[ShareIn]


class TransactionOut(ORM):
    id: int
    account_id: int
    booking_date: date
    value_date: date | None
    amount: Decimal
    currency: str
    payee: str
    booking_text: str
    purpose: str
    note: str
    custom_name: str | None = None
    is_manual: bool
    category_id: int | None
    category_source: CategorySource | None
    rule_id: int | None
    # Month the transaction counts towards (end-of-month salary → following month)
    budget_date: date
    budget_shift: BudgetShift | None
    category_confidence: float | None = None
    suggested_category_id: int | None = None
    suggestion_confidence: float | None = None
    # Linked merchant order: "confirmed" wins over "suggested"
    order_link: Literal["confirmed", "suggested"] | None = None
    # Real merchant behind a payment service (PayPal) from a confirmed order link
    linked_merchant: str | None = None
    # Empty unless the transaction is split
    splits: list[ShareOut] = []
    receipt_count: int = 0


class TransactionAccount(ORM):
    id: int
    name: str
    iban: str | None
    bank: str


class TransactionImport(ORM):
    id: int
    # "fints", "csv" (own column mapping) or a bank format such as "ing_csv"
    source: str
    filename: str | None
    created_at: datetime


class TransactionDetail(TransactionOut):
    """Everything stored about a transaction, for the detail view."""

    balance_after: Decimal | None
    counterparty_iban: str | None
    counterparty_bic: str | None
    mandate_id: str | None
    creditor_id: str | None
    end_to_end_ref: str | None
    created_at: datetime
    account: TransactionAccount
    import_batch: TransactionImport | None
    # The rule that assigned the category (category_source = "rule")
    rule: RuleOut | None = None


class TransactionPage(BaseModel):
    items: list[TransactionOut]
    total: int
    # Money in (positive) and money out (negative) of all matches, ignoring the direction filter
    sum_in: Decimal
    sum_out: Decimal


def _not_zero(value: Decimal) -> Decimal:
    if value == 0:
        raise ValueError(t("transactions.zero_amount"))
    return value


# Signed amount and payee of a manual transaction; the limits match the database columns
ManualAmount = Annotated[Decimal, Field(max_digits=12, decimal_places=2), AfterValidator(_not_zero)]
ManualPayee = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class TransactionIn(BaseModel):
    """A transaction entered by hand."""

    account_id: int | None = None  # None: the cash account
    booking_date: date
    amount: ManualAmount
    payee: ManualPayee
    note: str = ""
    category_id: int | None = None


class TransactionPatch(BaseModel):
    category_id: int | None = None
    note: str | None = None
    custom_name: str | None = Field(None, max_length=255)
    # Create a rule "payee contains …" straight from the correction
    create_rule: bool = False
    rule_pattern: str | None = None
    # Also apply the new rule to other transactions not assigned manually
    apply_rule: bool = True
    # Budget month: auto = automatic detection, next = following month, same = booking month
    budget_shift: Literal["auto", "next", "same"] | None = None
    # Only for manual transactions; None = unchanged, except account_id: null = the cash account
    booking_date: date | None = None
    amount: ManualAmount | None = None
    payee: ManualPayee | None = None
    account_id: int | None = None


class TransactionPatchOut(BaseModel):
    transaction: TransactionOut
    rule: RuleOut | None = None
    other_changed: int = 0


# --- Import ---------------------------------------------------------------


class ImportOut(ORM):
    id: int
    account_id: int
    filename: str | None
    rows_total: int
    rows_imported: int
    rows_duplicate: int
    rows_categorized: int
    account_created: bool = False
    # Recognized file layout, e.g. "Sparkasse", or the name of a saved mapping
    format_name: str | None = None


class CsvFormatOut(BaseModel):
    id: str
    name: str
    hint: str


class CsvMappingIn(BaseModel):
    delimiter: str = Field(max_length=1)
    header_row: int = Field(ge=0)
    columns: dict[str, int]
    date_format: str = "dd.mm.yyyy"
    decimal: Literal["comma", "point"] = "comma"


class CsvSuggestion(BaseModel):
    columns: dict[str, int]
    date_format: str
    decimal: str


class CsvPreviewOut(BaseModel):
    """Result of looking at a file before importing it."""

    # Built-in layout or saved mapping that recognizes the file; null if unknown
    format_name: str | None
    delimiter: str
    header_row: int
    columns: list[str]
    rows: list[list[str]]
    suggestion: CsvSuggestion


class CsvProfileOut(ORM):
    id: int
    name: str
    created_at: datetime


# --- AI -------------------------------------------------------------------


class AiModelInfo(BaseModel):
    trained_at: datetime
    samples: int
    corrections: int
    classes: int
    accuracy: float | None


class LlmInfo(BaseModel):
    configured: bool
    reachable: bool
    model_available: bool
    model: str
    error: str | None
    running: bool = False
    done: int = 0
    total: int = 0
    failed: int = 0


class AiStatus(BaseModel):
    enabled: bool
    auto_threshold: float
    model: AiModelInfo | None
    llm: LlmInfo
    ai_categorized: int
    suggestions: int
    uncategorized: int


class RecategorizeIn(BaseModel):
    use_llm: bool = True


class RecategorizeOut(BaseModel):
    assigned: int
    suggested: int
    llm_queued: int


# --- Overview -------------------------------------------------------------


class CategorySum(BaseModel):
    category_id: int | None
    name: str
    amount: Decimal
    count: int
    children: list["CategorySum"] = []


class MonthTotal(BaseModel):
    month: str
    income: Decimal
    expenses: Decimal


class OverviewOut(BaseModel):
    month: str
    income: Decimal
    expenses: Decimal
    net: Decimal
    transfers: Decimal
    # Of which income booked in the previous month (end-of-month salary)
    income_from_previous_month: Decimal = Decimal("0.00")
    uncategorized_count: int
    expense_categories: list[CategorySum]
    income_categories: list[CategorySum]
    history: list[MonthTotal]


class YearAmounts(BaseModel):
    """One line of the yearly overview. Amounts are what was spent or received, net: income minus expenses."""

    # January to December. None: no data
    amounts: list[Decimal | None]
    total: Decimal
    # Total of the year before, None if that year has no data
    previous_total: Decimal | None
    # Sums of the compared months in this year and the year before, None if no month is compared
    compared_current: Decimal | None
    compared_previous: Decimal | None


class YearSum(YearAmounts):
    # Per month that is over and has data
    average: Decimal | None


class YearCategory(YearAmounts):
    # None: uncategorized
    category_id: int | None
    name: str
    children: list["YearCategory"] = []


class YearMonth(BaseModel):
    month: str
    # The month is not over yet
    running: bool


class YearCompared(BaseModel):
    """The months that are over and have data in this year and the year before."""

    months: int
    first: str
    last: str


class YearReportOut(BaseModel):
    year: int
    # Whether anything is booked in the year, transfers aside
    has_data: bool
    months: list[YearMonth]
    compared: YearCompared | None
    income: YearSum
    expenses: YearSum
    net: YearSum
    income_categories: list[YearCategory]
    expense_categories: list[YearCategory]


class RecurringPriceChange(BaseModel):
    before: Decimal
    now: Decimal
    # First payment at the new price
    since: date


class RecurringItem(BaseModel):
    """One running series of recurring payments. Amounts are positive."""

    # The latest transaction of the series, to hide or show it
    transaction_id: int
    name: str
    # Finds the payments of this payee in the transaction list
    search: str
    category_id: int | None
    category_name: str | None
    main_category_id: int | None
    rhythm: Literal["monthly", "two_months", "quarterly", "four_months", "half_year", "yearly"]
    amount: Decimal
    monthly_amount: Decimal
    last_date: date
    # Payments of the current run
    count: int
    account_id: int
    price_change: RecurringPriceChange | None
    hidden: bool


class RecurringReportOut(BaseModel):
    month: str
    # The day the series are judged on
    reference: date
    # Largest per month first, hidden ones included
    items: list[RecurringItem]
    # Over the items that are not hidden, like `price_rises`
    total_per_month: Decimal
    # None without a finished month with income
    income_average: Decimal | None
    price_rises: int


class RecurringHiddenIn(BaseModel):
    hidden: bool


# --- Budgets --------------------------------------------------------------


class ReportMonth(BaseModel):
    month: str
    # Spent (expenses) or received (income), negative when refunds outweigh. None: no data.
    amount: Decimal | None
    # The amount of the same month a year earlier
    previous: Decimal | None
    # Monthly budget valid then, without carry-over
    budget: Decimal | None
    # The month is not over yet
    running: bool


class ReportComparison(BaseModel):
    """Totals of the months that are over and have data in both years."""

    current: Decimal
    previous: Decimal
    months: int


class ReportPayee(BaseModel):
    # As delivered by the bank, may be empty
    name: str
    amount: Decimal
    count: int


class CategoryReportOut(BaseModel):
    category_id: int
    month: str
    months: list[ReportMonth]
    # Transactions of the category in the shown months
    count: int
    # Over the months that are over and have data
    average: Decimal | None
    comparison: ReportComparison | None
    # Spending in a month with a budget does not fully count against it
    budget_partial: bool
    # The largest payees of the shown months
    payees: list[ReportPayee]
    # Sum over all payees with a positive amount
    payee_total: Decimal


class BudgetIn(BaseModel):
    # YYYY-MM, the first month the amount applies to
    month: str
    # Required: what the amount is for
    period: BudgetPeriod
    # Required: null ends the budget
    amount: Decimal | None = Field(gt=0, max_digits=12, decimal_places=2)
    # Required: move what is left or overspent to the next month. Ignored for yearly budgets and when it ends.
    carry_over: bool


class BudgetOut(BaseModel):
    category_id: int
    name: str
    parent_id: int | None
    period: BudgetPeriod
    amount: Decimal
    carry_over: bool
    # What earlier months left over (positive) or overspent (negative)
    carried: Decimal
    # amount + carried, can be zero or negative
    available: Decimal
    # Spending on shared accounts, the same for every user. Monthly: of the month.
    # Yearly: from January up to and including the month.
    spent: Decimal
    # Spending on the private accounts the user can see, over the same time
    private_spent: Decimal
    # A subcategory with a yearly budget and spending in the month does not count here
    leaves_out_yearly: bool


class BudgetOverviewOut(BaseModel):
    month: str
    budgets: list[BudgetOut]
    # Monthly budgets only. A main category with one counts once, without its subcategory budgets.
    total_available: Decimal
    total_spent: Decimal
    # Spending of the month on shared accounts that no budget covers, and its uncategorized part
    unbudgeted: Decimal
    uncategorized: Decimal


class BudgetSuggestionOut(BaseModel):
    # None without enough data
    amount: Decimal | None


# --- Budget month ---------------------------------------------------------


class BudgetSettingsIn(BaseModel):
    salary_shift_enabled: bool = True
    salary_shift_days: int = Field(7, ge=1, le=15)
    salary_category_ids: list[int] = []
    salary_payees: list[str] = Field([], max_length=50)
    salary_auto_detect: bool = True


class BudgetSettingsOut(BudgetSettingsIn, ORM):
    # How many transactions are currently assigned to a different month
    shifted_count: int = 0


# --- Transfers ------------------------------------------------------------


class ExtraAccountIn(BaseModel):
    """An own account that is not tracked in Budgie."""

    name: str = Field(max_length=100)
    iban: str = Field(max_length=50)


class ExtraAccountOut(BaseModel):
    name: str
    iban: str


class TransferSettingsIn(BaseModel):
    auto_detect: bool = True
    extra_accounts: list[ExtraAccountIn] = Field([], max_length=50)


class TransferAccountOut(BaseModel):
    name: str
    iban: str


class TransferSettingsOut(BaseModel):
    auto_detect: bool
    extra_accounts: list[ExtraAccountOut]
    account_ibans: list[TransferAccountOut]
    # Transactions currently marked as detected transfers
    detected_count: int = 0
    # Transactions reassigned by the last save
    changed: int = 0


# --- FinTS ----------------------------------------------------------------

ING_BANK_CODE = "50010517"


class FintsStatus(BaseModel):
    enabled: bool
    missing: list[str]


class BankOut(BaseModel):
    """Entry of the bank directory."""

    bank_code: str
    name: str
    location: str
    bic: str
    server_url: str | None


class BankConnectionIn(BaseModel):
    # Defaults to ING, which Budgie supported first
    name: str = Field("ING", min_length=1, max_length=100)
    login: str = Field(min_length=1, max_length=100)
    customer_id: str | None = Field(None, max_length=100)
    bank_code: str = Field(ING_BANK_CODE, pattern=r"^\d{8}$")
    # Without an address, it is taken from the bank directory
    server_url: str | None = Field(None, pattern=r"^https://", max_length=255)


class BankConnectionPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    login: str | None = Field(None, min_length=1, max_length=100)
    customer_id: str | None = Field(None, max_length=100)
    server_url: str | None = Field(None, pattern=r"^https://", max_length=255)
    # Asks for the TAN mechanism (and TAN medium) again on the next sync
    reset_tan_mechanism: bool = False
    # Automatic fetching. Enabling needs a stored PIN; disabling deletes it.
    auto_sync_enabled: bool | None = None
    # Hours between fetches (PSD2 limits unattended access, see fints/autosync.py)
    auto_sync_interval_hours: Literal[6, 12, 24] | None = None
    # Write-only: stored encrypted, never returned
    pin: str | None = Field(None, min_length=1, max_length=100)


class LinkedAccount(ORM):
    id: int
    name: str
    iban: str | None


class BankConnectionOut(ORM):
    id: int
    name: str
    bank_code: str
    server_url: str
    login_hint: str
    tan_mechanism_name: str | None
    last_sync_at: datetime | None
    last_error: str | None
    auto_sync_enabled: bool
    auto_sync_interval_hours: int
    has_stored_pin: bool
    # A manual sync already stored the bank settings (see autosync.has_client_state)
    auto_sync_ready: bool
    next_auto_sync_at: datetime | None
    # "tan_required", "pin_rejected", "locked" or "manual_sync_required"
    auto_sync_paused_reason: str | None
    accounts: list[LinkedAccount] = []


class SyncIn(BaseModel):
    pin: str = Field(min_length=1, max_length=100)
    start_date: date | None = None


class TanIn(BaseModel):
    tan: str = Field(min_length=1, max_length=100)


class ChoiceIn(BaseModel):
    option: str = Field(min_length=1, max_length=100)


class ChoiceOption(BaseModel):
    id: str
    name: str
    decoupled: bool = False


class SyncResult(BaseModel):
    iban: str
    account_id: int | None = None
    account_name: str | None = None
    account_created: bool = False
    since: date | None = None
    import_id: int | None = None
    rows_total: int = 0
    rows_imported: int = 0
    rows_duplicate: int = 0
    rows_categorized: int = 0
    skipped: str | None = None


class SyncJobOut(BaseModel):
    id: str
    connection_id: int
    state: str
    message: str
    decoupled: bool
    challenge: str | None
    challenge_image: str | None
    challenge_hhduc: str | None = None
    choice_kind: str | None = None
    options: list[ChoiceOption] = []
    error: str | None
    results: list[SyncResult]
    progress_done: int = 0
    progress_total: int = 0


# --- Merchant accounts and orders -----------------------------------------


class MerchantAccountIn(BaseModel):
    kind: Literal["amazon", "paypal"] = "amazon"
    name: str | None = Field(None, min_length=1, max_length=100)  # default: the kind's name
    match_pattern: str | None = Field(None, min_length=1, max_length=255)


class MerchantAccountPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    match_pattern: str | None = Field(None, min_length=1, max_length=255)


class MerchantAccountOut(BaseModel):
    id: int
    kind: str
    name: str
    match_pattern: str
    orders_count: int
    linked_count: int  # confirmed links
    suggested_count: int
    last_import_at: datetime | None
    first_order_date: date | None
    last_order_date: date | None


class MerchantImportOut(BaseModel):
    orders_total: int
    orders_new: int
    orders_updated: int
    items: int
    refunds: int
    links_confirmed: int
    links_suggested: int


class MerchantOrderSummaryOut(BaseModel):
    id: int
    order_number: str
    order_date: date
    total: Decimal
    currency: str
    status: str
    item_count: int
    first_item: str | None
    counterparty: str | None
    linked: bool


class MerchantOrderItemOut(ORM):
    name: str
    asin: str | None
    quantity: int
    amount: Decimal | None
    ship_date: date | None


class LinkedOrderOut(BaseModel):
    id: int
    merchant_id: int
    merchant_name: str
    merchant_kind: str
    order_number: str
    order_date: date
    total: Decimal
    currency: str
    status: str
    payment_method: str
    refunded: Decimal | None
    counterparty: str | None
    items: list[MerchantOrderItemOut]


class TransactionOrderLinkOut(BaseModel):
    link_id: int
    status: Literal["confirmed", "suggested"]
    method: Literal["order_number", "amount", "manual"]
    order: LinkedOrderOut


class TransactionOrderIn(BaseModel):
    order_id: int


class TransactionBriefOut(BaseModel):
    """Compact transaction for the order review lists."""

    id: int
    booking_date: date
    amount: Decimal
    currency: str
    payee: str
    purpose: str
    custom_name: str | None
    account_name: str


class ReviewSuggestionOut(BaseModel):
    link_id: int
    method: Literal["order_number", "amount", "manual"]
    order: LinkedOrderOut
    transaction: TransactionBriefOut
    # Several bookings fit the same order (or several orders the same booking): check one by one
    conflict: bool = False


class ReviewOpenOrderOut(BaseModel):
    order: LinkedOrderOut
    candidates: list[TransactionBriefOut]  # several candidates: the case automatic matching skipped


class MerchantReviewOut(BaseModel):
    suggestions: list[ReviewSuggestionOut]
    open_orders: list[ReviewOpenOrderOut]  # capped; open_orders_count is the total
    suggestions_count: int
    open_orders_count: int


class ReviewConfirmIn(BaseModel):
    link_ids: list[int] | None = None  # None or empty: all current suggestions of the merchant


class ReviewConfirmOut(BaseModel):
    confirmed: int
    skipped: int = 0  # conflicting suggestions left alone by "confirm all"


# --- Receipts -------------------------------------------------------------


class ReceiptItemOut(BaseModel):
    name: str
    quantity: Decimal | None
    # Signed like the transaction
    amount: Decimal
    category_id: int | None
    category_source: Literal["learned", "transaction", "manual"] | None


class ReceiptOut(BaseModel):
    id: int
    transaction_id: int
    filename: str
    content_type: str
    size: int
    created_at: datetime
    status: ReceiptStatus
    read_by: ReceiptReadBy | None
    # Text recognition can be run on it now (POST /receipts/{id}/read)
    can_read: bool
    merchant: str | None
    receipt_date: date | None
    total: Decimal | None
    applied: bool
    items: list[ReceiptItemOut]


class ReceiptItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    quantity: Decimal | None = None
    amount: Decimal
    category_id: int | None = None


class ReceiptItemsIn(BaseModel):
    items: list[ReceiptItemIn]


class ReceiptApplyOut(BaseModel):
    receipt: ReceiptOut
    transaction: TransactionOut


# --- Own payee logos ------------------------------------------------------


class PayeeLogoOut(BaseModel):
    id: int
    pattern: str
    source_host: str | None
    version: str  # changes with every replacement, for cacheable image URLs


class PayeeLogoFetchIn(BaseModel):
    website: str = Field(min_length=1, max_length=2000)


class PayeeLogoFetchOut(BaseModel):
    image: str  # base64 encoded file, as the website sent it
    media_type: str
    source_host: str
