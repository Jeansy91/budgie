export type OrderLinkStatus = 'confirmed' | 'suggested';
export type MerchantKind = 'amazon' | 'paypal';

export type Kind = 'expense' | 'income' | 'transfer';

export interface Me {
	id: number;
	username: string;
	display_name: string;
	is_admin: boolean;
	household_name: string;
	/** UI language; null = follow the browser */
	language: 'de' | 'en' | null;
}

export interface User {
	id: number;
	username: string;
	display_name: string;
	is_admin: boolean;
	/** Has two-factor sign-in or a passkey */
	protected: boolean;
}

export interface SetupStatus {
	needs_setup: boolean;
	/** At least one passkey exists on this server */
	passkey_login: boolean;
}

export type LoginResult = { second_factor_required: false; me: Me } | { second_factor_required: true; me: null };

export interface Passkey {
	id: number;
	name: string;
	created_at: string;
	last_used_at: string | null;
}

export interface SecurityStatus {
	/** False without BUDGIE_SECRET_KEY on the server */
	totp_available: boolean;
	totp_enabled: boolean;
	recovery_codes_left: number;
	passkeys: Passkey[];
}

export interface TotpSetup {
	secret: string;
	uri: string;
	/** data:image/svg+xml URI */
	qr_svg: string;
}

export interface Account {
	id: number;
	name: string;
	iban: string | null;
	bank: string;
	currency: string;
	shared: boolean;
	member_ids: number[];
	balance: string | null;
	transaction_count: number;
	bank_connection_id: number | null;
	/** Cash account for transactions recorded by hand */
	is_cash: boolean;
}

export interface Category {
	id: number;
	name: string;
	parent_id: number | null;
	kind: Kind;
	sort_order: number;
	children: Category[];
}

export interface Rule {
	id: number;
	category_id: number;
	field: 'payee' | 'recipient' | 'sender' | 'purpose' | 'any';
	match_type: 'contains' | 'equals' | 'starts_with' | 'regex';
	pattern: string;
	priority: number;
	active: boolean;
	match_count: number;
}

/** One part of a split transaction; the amount is signed like the transaction */
export interface Share {
	/** null only after the category was deleted */
	category_id: number | null;
	amount: string;
	description: string;
}

export interface ReceiptItem {
	name: string;
	quantity: string | null;
	/** Signed like the transaction: an article on an expense is negative, a discount positive */
	amount: string;
	category_id: number | null;
	category_source: 'learned' | 'transaction' | 'manual' | null;
}

/** A file attached to a transaction; items are a proposal until applied */
export interface Receipt {
	id: number;
	transaction_id: number;
	filename: string;
	content_type: string;
	size: number;
	created_at: string;
	status: 'parsed' | 'no_text' | 'unreadable' | 'image';
	/** How the text was read: from the text layer of a PDF or by text recognition */
	read_by: 'text' | 'ocr' | null;
	/** Text recognition can be started now */
	can_read: boolean;
	merchant: string | null;
	receipt_date: string | null;
	total: string | null;
	applied: boolean;
	items: ReceiptItem[];
}

export interface Transaction {
	id: number;
	account_id: number;
	booking_date: string;
	value_date: string | null;
	amount: string;
	currency: string;
	payee: string;
	booking_text: string;
	purpose: string;
	note: string;
	/** User-defined display name; payee and purpose stay as delivered by the bank */
	custom_name: string | null;
	category_id: number | null;
	category_source: 'manual' | 'rule' | 'model' | 'llm' | 'transfer' | 'split' | null;
	rule_id: number | null;
	/** Date that decides which month the transaction counts towards (end-of-month salary → 1st of next month) */
	budget_date: string;
	/** Manual override: null = automatic */
	budget_shift: 'next' | 'same' | null;
	category_confidence: number | null;
	suggested_category_id: number | null;
	suggestion_confidence: number | null;
	/** Linked merchant order: confirmed wins over suggested */
	order_link: OrderLinkStatus | null;
	/** Real merchant behind a payment service (PayPal), from a confirmed order link */
	linked_merchant: string | null;
	/** Shares of a split transaction, empty if not split */
	splits: Share[];
	receipt_count: number;
	/** Recorded by hand: date, amount, description and account can be edited, and it can be deleted */
	is_manual: boolean;
}

/** Everything stored about a transaction (GET /transactions/{id}) */
export interface TransactionDetail extends Transaction {
	balance_after: string | null;
	counterparty_iban: string | null;
	counterparty_bic: string | null;
	mandate_id: string | null;
	creditor_id: string | null;
	end_to_end_ref: string | null;
	created_at: string;
	account: { id: number; name: string; iban: string | null; bank: string };
	import_batch: {
		id: number;
		source: string;
		filename: string | null;
		created_at: string;
	} | null;
	/** The rule that assigned the category */
	rule: Rule | null;
}

export interface AiStatus {
	enabled: boolean;
	auto_threshold: number;
	model: {
		trained_at: string;
		samples: number;
		corrections: number;
		classes: number;
		accuracy: number | null;
	} | null;
	llm: {
		configured: boolean;
		reachable: boolean;
		model_available: boolean;
		model: string;
		error: string | null;
		running: boolean;
		done: number;
		total: number;
		failed: number;
	};
	ai_categorized: number;
	suggestions: number;
	uncategorized: number;
}

export interface BudgetSettings {
	salary_shift_enabled: boolean;
	salary_shift_days: number;
	salary_category_ids: number[];
	salary_payees: string[];
	salary_auto_detect: boolean;
	shifted_count: number;
}

export interface TransferSettings {
	auto_detect: boolean;
	extra_accounts: { name: string; iban: string }[];
	account_ibans: { name: string; iban: string }[];
	detected_count: number;
	/** Transactions reassigned by the last save */
	changed: number;
}

export interface CategorySum {
	category_id: number | null;
	name: string;
	amount: string;
	count: number;
	children: CategorySum[];
}

export interface Overview {
	month: string;
	income: string;
	expenses: string;
	net: string;
	transfers: string;
	income_from_previous_month: string;
	uncategorized_count: number;
	expense_categories: CategorySum[];
	income_categories: CategorySum[];
	history: { month: string; income: string; expenses: string }[];
}

export interface ImportResult {
	id: number;
	account_id: number;
	filename: string | null;
	rows_total: number;
	rows_imported: number;
	rows_duplicate: number;
	rows_categorized: number;
	account_created: boolean;
	format_name: string | null;
}

export interface CsvFormat {
	id: string;
	name: string;
	hint: string;
}

export type CsvField =
	| 'booking_date'
	| 'value_date'
	| 'payee'
	| 'purpose'
	| 'booking_text'
	| 'amount'
	| 'debit'
	| 'credit'
	| 'balance'
	| 'currency'
	| 'counterparty_iban';

export interface CsvPreview {
	format_name: string | null;
	delimiter: string;
	header_row: number;
	columns: string[];
	rows: string[][];
	suggestion: {
		columns: Partial<Record<CsvField, number>>;
		date_format: string;
		decimal: 'comma' | 'point';
	};
}

export interface CsvProfile {
	id: number;
	name: string;
	created_at: string;
}

export interface Bank {
	bank_code: string;
	name: string;
	location: string;
	bic: string;
	server_url: string | null;
}

export interface FintsStatus {
	enabled: boolean;
	missing: string[];
}

export interface BankConnection {
	id: number;
	name: string;
	bank_code: string;
	server_url: string;
	login_hint: string;
	tan_mechanism_name: string | null;
	last_sync_at: string | null;
	last_error: string | null;
	auto_sync_enabled: boolean;
	auto_sync_interval_hours: number;
	has_stored_pin: boolean;
	/** A manual sync stored the bank settings, so automatic fetching can start */
	auto_sync_ready: boolean;
	next_auto_sync_at: string | null;
	/** Why automatic fetching is paused (needs the user), or null */
	auto_sync_paused_reason: 'tan_required' | 'pin_rejected' | 'locked' | 'manual_sync_required' | null;
	accounts: { id: number; name: string; iban: string | null }[];
}

export interface SyncResult {
	iban: string;
	account_id: number | null;
	account_name: string | null;
	account_created: boolean;
	since: string | null;
	rows_total: number;
	rows_imported: number;
	rows_duplicate: number;
	rows_categorized: number;
	skipped: string | null;
}

export interface SyncJob {
	id: string;
	connection_id: number;
	state: 'running' | 'need_choice' | 'need_tan' | 'done' | 'error' | 'cancelled';
	message: string;
	decoupled: boolean;
	challenge: string | null;
	challenge_image: string | null;
	challenge_hhduc: string | null;
	choice_kind: 'tan_mechanism' | 'tan_medium' | null;
	options: { id: string; name: string; decoupled: boolean }[];
	error: string | null;
	results: SyncResult[];
	/** Accounts handled so far / in total (0 until the account list is known) */
	progress_done: number;
	progress_total: number;
}

export interface MerchantAccount {
	id: number;
	kind: MerchantKind;
	name: string;
	match_pattern: string;
	orders_count: number;
	/** Orders with a confirmed link */
	linked_count: number;
	suggested_count: number;
	last_import_at: string | null;
	first_order_date: string | null;
	last_order_date: string | null;
}

export interface MerchantImportResult {
	orders_total: number;
	orders_new: number;
	orders_updated: number;
	items: number;
	refunds: number;
	links_confirmed: number;
	links_suggested: number;
}

export interface MerchantOrderSummary {
	id: number;
	order_number: string;
	order_date: string;
	total: string;
	currency: string;
	status: string;
	item_count: number;
	first_item: string | null;
	/** PayPal: the merchant that was paid */
	counterparty: string | null;
	linked: boolean;
}

export interface MerchantOrderItem {
	name: string;
	asin: string | null;
	quantity: number;
	amount: string | null;
	ship_date: string | null;
}

export interface MerchantOrder {
	id: number;
	merchant_id: number;
	merchant_name: string;
	merchant_kind: MerchantKind;
	order_number: string;
	order_date: string;
	total: string;
	currency: string;
	status: string;
	payment_method: string;
	refunded: string | null;
	counterparty: string | null;
	items: MerchantOrderItem[];
}

export interface TransactionOrderLink {
	link_id: number;
	status: OrderLinkStatus;
	method: 'order_number' | 'amount' | 'manual';
	order: MerchantOrder;
}

/** Compact bank transaction of the order review lists */
export interface TransactionBrief {
	id: number;
	booking_date: string;
	amount: string;
	currency: string;
	payee: string;
	purpose: string;
	custom_name: string | null;
	account_name: string;
}

export interface ReviewSuggestion {
	link_id: number;
	method: TransactionOrderLink['method'];
	order: MerchantOrder;
	transaction: TransactionBrief;
	/** Several bookings fit this order (or several orders this booking): check one by one */
	conflict: boolean;
}

export interface ReviewOpenOrder {
	order: MerchantOrder;
	/** Debits that fit amount, date and merchant: several of them is the case automatic matching skipped */
	candidates: TransactionBrief[];
}

export interface MerchantReview {
	suggestions: ReviewSuggestion[];
	/** Capped; `open_orders_count` is the total */
	open_orders: ReviewOpenOrder[];
	suggestions_count: number;
	open_orders_count: number;
}

export interface PayeeLogo {
	id: number;
	/** Normalized phrase a payee name has to contain as whole words */
	pattern: string;
	source_host: string | null;
	/** Changes when the image is replaced */
	version: string;
}

/** What the amount of a budget is for: a month or a calendar year */
export type BudgetPeriod = 'month' | 'year';

/** A budget that applies in a month, with its spending */
export interface Budget {
	category_id: number;
	name: string;
	parent_id: number | null;
	period: BudgetPeriod;
	amount: string;
	/** What is left or overspent moves to the next month */
	carry_over: boolean;
	/** What earlier months left over, negative when they overspent */
	carried: string;
	/** amount plus carried, can be zero or negative */
	available: string;
	/** Spending on shared accounts, the same for every user. Yearly budgets count from January. */
	spent: string;
	/** Spending on the private accounts the user can see */
	private_spent: string;
	/** A subcategory with a yearly budget and spending in the month does not count here */
	leaves_out_yearly: boolean;
}

export interface CategoryReportMonth {
	month: string;
	/** Spent or received, null without data */
	amount: string | null;
	previous: string | null;
	budget: string | null;
	running: boolean;
}

export interface CategoryReport {
	category_id: number;
	month: string;
	months: CategoryReportMonth[];
	count: number;
	average: string | null;
	comparison: { current: string; previous: string; months: number } | null;
	budget_partial: boolean;
	payees: { name: string; amount: string; count: number }[];
	payee_total: string;
}

export interface YearAmounts {
	/** January to December, null without data */
	amounts: (string | null)[];
	total: string;
	/** Null when the year before has no data */
	previous_total: string | null;
	/** Sums of the compared months, null when there are none */
	compared_current: string | null;
	compared_previous: string | null;
}

export interface YearSum extends YearAmounts {
	average: string | null;
}

export interface YearCategory extends YearAmounts {
	/** Null: uncategorized */
	category_id: number | null;
	name: string;
	children: YearCategory[];
}

export type Rhythm = 'monthly' | 'two_months' | 'quarterly' | 'four_months' | 'half_year' | 'yearly';

export interface RecurringItem {
	/** The latest transaction of the series, to hide or show it */
	transaction_id: number;
	name: string;
	/** Finds the payments of this payee in the transaction list */
	search: string;
	category_id: number | null;
	category_name: string | null;
	main_category_id: number | null;
	rhythm: Rhythm;
	amount: string;
	monthly_amount: string;
	last_date: string;
	count: number;
	account_id: number;
	price_change: { before: string; now: string; since: string } | null;
	hidden: boolean;
}

export interface RecurringReport {
	month: string;
	reference: string;
	items: RecurringItem[];
	total_per_month: string;
	income_average: string | null;
	price_rises: number;
}

export interface YearReport {
	year: number;
	has_data: boolean;
	months: { month: string; running: boolean }[];
	compared: { months: number; first: string; last: string } | null;
	income: YearSum;
	expenses: YearSum;
	net: YearSum;
	income_categories: YearCategory[];
	expense_categories: YearCategory[];
}

export interface BudgetOverview {
	month: string;
	budgets: Budget[];
	total_available: string;
	total_spent: string;
	unbudgeted: string;
	uncategorized: string;
}
