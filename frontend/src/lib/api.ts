import { goto } from '$app/navigation';
import { getLocale, t } from '#lib/i18n/index.svelte.ts';
import type { AuthenticationCredentialJSON, RegistrationCredentialJSON } from '#lib/auth/webauthn.ts';
import type {
	Account,
	BankConnection,
	BudgetOverview,
	CategoryReport,
	RecurringReport,
	YearReport,
	BudgetPeriod,
	BudgetSettings,
	Category,
	MerchantAccount,
	MerchantKind,
	MerchantImportResult,
	MerchantOrderSummary,
	MerchantReview,
	Receipt,
	Rule,
	Share,
	Transaction,
	PayeeLogo,
	TransactionBrief,
	TransactionOrderLink,
	TransferSettings,
	User,
	LoginResult,
	Me,
	Passkey,
	SecurityStatus,
	SetupStatus,
	TotpSetup
} from '#lib/types.ts';

export class ApiError extends Error {
	constructor(
		public status: number,
		message: string,
		/** Machine-readable reason, when the API sends one (detail.code) */
		public code?: string
	) {
		super(message);
	}
}

interface ValidationIssue {
	type: string;
	loc?: (string | number)[];
	msg: string;
	ctx?: Record<string, unknown>;
}

/** Request validation errors (422) come from Pydantic in English; translate the common ones. */
function validationMessage(issue: ValidationIssue): string {
	const field = String(issue.loc?.at(-1) ?? '');
	const params = { field, min: String(issue.ctx?.min_length ?? ''), max: String(issue.ctx?.max_length ?? '') };
	switch (issue.type) {
		case 'missing':
			return t('errors.validation.missing', params);
		case 'string_too_short':
			return t('errors.validation.tooShort', params);
		case 'string_too_long':
			return t('errors.validation.tooLong', params);
		case 'string_pattern_mismatch':
			return t('errors.validation.pattern', params);
		default:
			return issue.msg;
	}
}

function errorMessage(body: unknown, status: number): string {
	const detail = (body as { detail?: unknown })?.detail;
	if (typeof detail === 'string') return detail;
	if (detail && typeof detail === 'object' && 'message' in detail) return String(detail.message);
	if (Array.isArray(detail) && detail[0]?.msg) return (detail as ValidationIssue[]).map(validationMessage).join(', ');
	return t('errors.http', { status: String(status) });
}

export async function api<T = unknown>(
	path: string,
	options: {
		method?: string;
		body?: unknown;
		form?: FormData;
		params?: Record<string, unknown>;
		/** Lets the request finish when the page is closed */
		keepalive?: boolean;
	} = {}
): Promise<T> {
	let url = `/api${path}`;
	if (options.params) {
		const qs = new URLSearchParams();
		for (const [k, v] of Object.entries(options.params)) {
			if (v !== undefined && v !== null && v !== '' && v !== false) qs.set(k, String(v));
		}
		if ([...qs].length) url += `?${qs}`;
	}
	// The API answers in the UI language (error messages, default category names)
	const headers: Record<string, string> = { 'Accept-Language': getLocale() };
	const init: RequestInit = { method: options.method ?? 'GET', credentials: 'same-origin', headers, keepalive: options.keepalive };
	if (options.form) {
		init.body = options.form;
	} else if (options.body !== undefined) {
		init.body = JSON.stringify(options.body);
		headers['Content-Type'] = 'application/json';
	}
	const res = await fetch(url, init);
	if (res.status === 401 && !path.startsWith('/auth/')) {
		await goto('/login');
	}
	if (res.status === 204) return undefined as T;
	const body = await res.json().catch(() => null);
	if (!res.ok) {
		const code = (body as { detail?: { code?: string } })?.detail?.code;
		throw new ApiError(res.status, errorMessage(body, res.status), typeof code === 'string' ? code : undefined);
	}
	return body as T;
}

// --- Transactions --------------------------------------------------------------------------------

export const listTransactions = (params: Record<string, unknown>) =>
	api<{ items: Transaction[]; total: number; sum_in: string; sum_out: string }>('/transactions', { params });

export const updateTransaction = (id: number, body: Record<string, unknown>) =>
	api<{ transaction: Transaction }>(`/transactions/${id}`, { method: 'PATCH', body });

// --- Categories and rules ------------------------------------------------------------------------

export const listCategories = () => api<Category[]>('/categories');

export const createCategory = (body: { name: string; kind?: Category['kind']; parent_id?: number }) =>
	api('/categories', { method: 'POST', body });

export const updateCategory = (id: number, body: { name?: string; kind?: Category['kind']; parent_id?: number | null }) =>
	api(`/categories/${id}`, { method: 'PATCH', body });

export const listRules = () => api<Rule[]>('/rules');

/** `params.apply: 'false'` saves the rule without applying it to existing transactions */
export const createRule = (
	body: Pick<Rule, 'field' | 'match_type' | 'pattern'> & { category_id: number | null; priority?: number },
	params?: { apply?: 'false' }
) => api<Rule>('/rules', { method: 'POST', body, params });

// --- Accounts, users and bank connections --------------------------------------------------------

export const listAccounts = () => api<Account[]>('/accounts');

export const listUsers = () => api<User[]>('/users');

export const listConnections = () => api<BankConnection[]>('/fints/connections');

export const updateConnection = (id: number, body: Record<string, unknown>) => api(`/fints/connections/${id}`, { method: 'PATCH', body });

export const logoutUser = () => api('/auth/logout', { method: 'POST' });

// --- Sign-in, two-factor and passkeys ------------------------------------------------------------

export const getSetupStatus = () => api<SetupStatus>('/auth/setup');

export const login = (username: string, password: string) =>
	api<LoginResult>('/auth/login', { method: 'POST', body: { username, password } });

/** A 6-digit code or a recovery code */
export const loginSecondFactor = (code: string) => api<Me>('/auth/login/second-factor', { method: 'POST', body: { code } });

export const getPasskeyLoginOptions = () => api<PublicKeyCredentialRequestOptionsJSON>('/auth/passkey/login/options', { method: 'POST' });

export const loginWithPasskey = (credential: AuthenticationCredentialJSON) =>
	api<Me>('/auth/passkey/login', { method: 'POST', body: { credential } });

export const getSecurity = () => api<SecurityStatus>('/auth/security');

export const setupTotp = (password: string) => api<TotpSetup>('/auth/totp/setup', { method: 'POST', body: { password } });

export const enableTotp = (code: string) => api<{ recovery_codes: string[] }>('/auth/totp/enable', { method: 'POST', body: { code } });

export const disableTotp = (password: string) => api<void>('/auth/totp/disable', { method: 'POST', body: { password } });

export const renewRecoveryCodes = (password: string) =>
	api<{ recovery_codes: string[] }>('/auth/recovery-codes', { method: 'POST', body: { password } });

export const getPasskeyOptions = (password: string) =>
	api<PublicKeyCredentialCreationOptionsJSON>('/auth/passkeys/options', { method: 'POST', body: { password } });

export const addPasskey = (name: string, credential: RegistrationCredentialJSON) =>
	api<Passkey>('/auth/passkeys', { method: 'POST', body: { name, credential } });

export const deletePasskey = (id: number) => api<void>(`/auth/passkeys/${id}`, { method: 'DELETE' });

/** Admin: removes two-factor sign-in and passkeys of another person and ends their sessions */
export const resetProtection = (userId: number) => api<void>(`/users/${userId}/protection`, { method: 'DELETE' });

// --- Settings ------------------------------------------------------------------------------------

export const getBudgetSettings = () => api<BudgetSettings>('/budget-month/settings');

export const saveBudgetSettings = (body: Omit<BudgetSettings, 'shifted_count'>, options: { keepalive?: boolean } = {}) =>
	api<BudgetSettings>('/budget-month/settings', { method: 'PUT', body, keepalive: options.keepalive });

export const getTransferSettings = () => api<TransferSettings>('/transfers/settings');

export const saveTransferSettings = (body: Pick<TransferSettings, 'auto_detect' | 'extra_accounts'>) =>
	api<TransferSettings>('/transfers/settings', { method: 'PUT', body });

// --- Merchant accounts (Amazon orders, PayPal payments) -----------------------------------------

export const listMerchants = () => api<MerchantAccount[]>('/merchants');

export const createMerchant = (body: { kind: MerchantKind; name?: string; match_pattern?: string }) =>
	api<MerchantAccount>('/merchants', { method: 'POST', body });

export const updateMerchant = (id: number, body: { name?: string; match_pattern?: string }) =>
	api<MerchantAccount>(`/merchants/${id}`, { method: 'PATCH', body });

export const deleteMerchant = (id: number) => api<void>(`/merchants/${id}`, { method: 'DELETE' });

export function importMerchantOrders(id: number, file: File) {
	const form = new FormData();
	form.append('file', file);
	return api<MerchantImportResult>(`/merchants/${id}/import`, { method: 'POST', form });
}

export const searchMerchantOrders = (id: number, params: { q?: string; amount?: string; limit?: number }) =>
	api<MerchantOrderSummary[]>(`/merchants/${id}/orders`, { params });

export const transactionOrders = (txId: number) => api<TransactionOrderLink[]>(`/transactions/${txId}/orders`);

export const linkOrder = (txId: number, orderId: number) =>
	api<TransactionOrderLink>(`/transactions/${txId}/orders`, { method: 'POST', body: { order_id: orderId } });

export const confirmOrderLink = (linkId: number) => api<TransactionOrderLink>(`/order-links/${linkId}/confirm`, { method: 'POST' });

export const removeOrderLink = (linkId: number) => api<void>(`/order-links/${linkId}`, { method: 'DELETE' });

export const getMerchantReview = (id: number) => api<MerchantReview>(`/merchants/${id}/review`);

/** Confirms the given suggestions, or all suggestions of the merchant without ids. Without ids, conflicting suggestions are skipped (`skipped`). */
export const confirmMerchantSuggestions = (id: number, linkIds?: number[]) =>
	api<{ confirmed: number; skipped: number }>(`/merchants/${id}/review/confirm`, { method: 'POST', body: { link_ids: linkIds } });

export const searchOrderTransactions = (merchantId: number, orderId: number, params: { q?: string; limit?: number }) =>
	api<TransactionBrief[]>(`/merchants/${merchantId}/orders/${orderId}/transactions`, { params });

// --- Split transactions and receipts ------------------------------------------------------------

export const saveSplits = (txId: number, splits: Share[]) =>
	api<Transaction>(`/transactions/${txId}/splits`, { method: 'PUT', body: { splits } });

export const removeSplits = (txId: number) => api<Transaction>(`/transactions/${txId}/splits`, { method: 'DELETE' });

export const listReceipts = (txId: number) => api<Receipt[]>(`/transactions/${txId}/receipts`);

export function uploadReceipt(txId: number, file: File) {
	const form = new FormData();
	form.append('file', file);
	return api<Receipt>(`/transactions/${txId}/receipts`, { method: 'POST', form });
}

/** Text recognition for a receipt that was attached without being read */
export const readReceipt = (id: number) => api<Receipt>(`/receipts/${id}/read`, { method: 'POST' });

export const receiptFileUrl = (id: number) => `/api/receipts/${id}/file`;

export const deleteReceipt = (id: number) => api<void>(`/receipts/${id}`, { method: 'DELETE' });

export interface ReceiptItemInput {
	name: string;
	quantity: string | null;
	amount: string;
	category_id: number | null;
}

export const saveReceiptItems = (id: number, items: ReceiptItemInput[]) =>
	api<{ receipt: Receipt; transaction: Transaction }>(`/receipts/${id}/items`, { method: 'PUT', body: { items } });

// --- Own payee logos -----------------------------------------------------------------------------

/** The server fetches the icon of the website; nothing is stored. `image` is the file as base64. */
export const fetchPayeeLogo = (website: string) =>
	api<{ image: string; media_type: string; source_host: string }>('/payee-logos/fetch', { method: 'POST', body: { website } });

export function savePayeeLogo(pattern: string, file: Blob, sourceHost: string | null) {
	const form = new FormData();
	form.append('pattern', pattern);
	form.append('file', file, 'logo');
	if (sourceHost) form.append('source_host', sourceHost);
	return api<PayeeLogo>('/payee-logos', { method: 'POST', form });
}

export const deletePayeeLogo = (id: number) => api<void>(`/payee-logos/${id}`, { method: 'DELETE' });

// --- Reports ---------------------------------------------------------------

export const getCategoryReport = (categoryId: number, month: string, accountId: string) =>
	api<CategoryReport>(`/reports/category/${categoryId}`, { params: { month, account_id: accountId } });

export const getYearReport = (year: number, accountId: string) =>
	api<YearReport>('/reports/year', { params: { year, account_id: accountId } });

export const getRecurringReport = (month: string, accountId: string) =>
	api<RecurringReport>('/reports/recurring', { params: { month, account_id: accountId } });
export const setRecurringHidden = (transactionId: number, hidden: boolean) =>
	api(`/reports/recurring/${transactionId}/hidden`, { method: 'PUT', body: { hidden } });

// --- Budgets ---------------------------------------------------------------

export const getBudgets = (month: string) => api<BudgetOverview>('/budgets', { params: { month } });
/** Sets the budget from `month` on; an amount of null ends it. */
export const setBudget = (categoryId: number, month: string, period: BudgetPeriod, amount: string | null, carryOver: boolean) =>
	api(`/budgets/${categoryId}`, { method: 'PUT', body: { month, period, amount, carry_over: carryOver } });
export const getBudgetSuggestion = (categoryId: number, month: string, period: BudgetPeriod) =>
	api<{ amount: string | null }>(`/budgets/${categoryId}/suggestion`, { params: { month, period } });
