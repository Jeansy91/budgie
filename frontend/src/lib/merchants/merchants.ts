import { withoutCardPrefixes } from '#lib/brands/match.ts';
import type { MessageKey } from '#lib/i18n/index.svelte.ts';
import { MERCHANT_KIND_INFO, MERCHANT_KINDS } from '#lib/merchants/kinds.ts';
import type {
	MerchantAccount,
	MerchantImportResult,
	MerchantKind,
	MerchantOrder,
	MerchantReview,
	ReviewOpenOrder,
	Transaction,
	TransactionBrief,
	TransactionOrderLink
} from '#lib/types.ts';

type Named = Pick<Transaction, 'custom_name' | 'linked_merchant' | 'payee' | 'booking_text'>;

export type ImportStatKey = 'ordersNew' | 'ordersUpdated' | 'items' | 'refunds' | 'linked' | 'suggested';

export interface ImportStat {
	key: ImportStatKey;
	count: number;
}

/** Compact summary of an order import: zero values are dropped, except new orders (always shown). */
export function importStats(r: MerchantImportResult): ImportStat[] {
	const all: ImportStat[] = [
		{ key: 'ordersNew', count: r.orders_new },
		{ key: 'ordersUpdated', count: r.orders_updated },
		{ key: 'items', count: r.items },
		{ key: 'refunds', count: r.refunds },
		{ key: 'linked', count: r.links_confirmed },
		{ key: 'suggested', count: r.links_suggested }
	];
	return all.filter((s) => s.count > 0 || s.key === 'ordersNew');
}

/** The "Order" section of a transaction: shown for linked transactions and for debits/refunds of households with merchant accounts. */
export function showOrderSection(tx: Pick<Transaction, 'amount'>, links: TransactionOrderLink[], merchantCount: number): boolean {
	return links.length > 0 || (merchantCount > 0 && Number(tx.amount) !== 0);
}

/** Amount filter for the manual order search: orders have positive totals, debits are negative. */
export function orderSearchAmount(amount: string): string {
	const n = Math.abs(Number(amount));
	return Number.isFinite(n) ? n.toFixed(2) : '';
}

/** Sure links first, then suggestions; stable inside each group. */
export function sortLinks(links: TransactionOrderLink[]): TransactionOrderLink[] {
	return [...links].sort((a, b) => Number(b.status === 'confirmed') - Number(a.status === 'confirmed'));
}

/** Name shown for a transaction: own name first, then the real merchant behind PayPal, then the payee. */
export function txName(tx: Named): string {
	return tx.custom_name || tx.linked_merchant || tx.payee || tx.booking_text;
}

/** The name replaces the payee, so the original payee goes into the second line. */
export function hasAlias(tx: Pick<Transaction, 'custom_name' | 'linked_merchant'>): boolean {
	return Boolean(tx.custom_name || tx.linked_merchant);
}

/** The real merchant is the displayed name (it does not win over an own name): the list adds a "via PayPal" hint. */
export function showsViaMerchant(tx: Pick<Transaction, 'custom_name' | 'linked_merchant'>): boolean {
	return !tx.custom_name && Boolean(tx.linked_merchant);
}

/** Name for the avatar: the real merchant, not "PayPal Europe S.a.r.l.", and not "VISA" */
export function avatarName(tx: Pick<Transaction, 'linked_merchant' | 'payee' | 'booking_text'>): string {
	return withoutCardPrefixes(tx.linked_merchant || tx.payee || tx.booking_text);
}

/** Real merchant of the confirmed links of a transaction (the first one if there are several). */
export function linkedMerchant(links: TransactionOrderLink[]): string | null {
	return links.find((l) => l.status === 'confirmed' && l.order.counterparty)?.order.counterparty ?? null;
}

/** Headline of the order section: PayPal payments are not "orders". */
export function orderSectionTitleKey(links: TransactionOrderLink[]): MessageKey {
	const [kind, ...others] = new Set(links.map((l) => l.order.merchant_kind));
	return kind && !others.length ? MERCHANT_KIND_INFO[kind].sectionTitleKey : 'orders.title';
}

// --- Merchant accounts ------------------------------------------------------------------------

export interface MerchantRow {
	kind: MerchantKind;
	/** null: no account of this kind yet, it is created with the first upload */
	merchant: MerchantAccount | null;
}

/** One row per merchant account and one for every kind without an account, grouped by kind. */
export function merchantRows(merchants: MerchantAccount[]): MerchantRow[] {
	return MERCHANT_KINDS.flatMap((kind): MerchantRow[] => {
		const mine = merchants.filter((m) => m.kind === kind);
		return mine.length ? mine.map((merchant) => ({ kind, merchant })) : [{ kind, merchant: null }];
	});
}

/** Proposed name for a further account of a kind, e.g. "Amazon 2". */
export function nextMerchantName(kind: MerchantKind, merchants: MerchantAccount[]): string {
	const base = MERCHANT_KIND_INFO[kind].name;
	const taken = new Set(merchants.map((m) => m.name.toLowerCase()));
	for (let n = 1; ; n++) {
		const name = n === 1 ? base : `${base} ${n}`;
		if (!taken.has(name.toLowerCase())) return name;
	}
}

// --- Review after an import ---------------------------------------------------------------------

/** Open orders shown before "show all" */
export const OPEN_ORDERS_PREVIEW = 10;
/** Items of an order shown in the review cards */
export const ITEMS_PREVIEW = 2;

/** Name of a bank transaction in the review: own name first, then payee, then the purpose. */
export function briefName(tx: Pick<TransactionBrief, 'custom_name' | 'payee' | 'purpose'>): string {
	return tx.custom_name || tx.payee || tx.purpose;
}

/** Title of an order: the merchant that was paid (PayPal) or the merchant account (Amazon). */
export function orderTitle(order: Pick<MerchantOrder, 'counterparty' | 'merchant_name'>): string {
	return order.counterparty || order.merchant_name;
}

/** The first items of an order and how many more there are. */
export function itemsPreview<T>(items: T[], max = ITEMS_PREVIEW): { shown: T[]; more: number } {
	return { shown: items.slice(0, max), more: Math.max(0, items.length - max) };
}

/** Open orders to show: all of them when expanded, otherwise the first few. */
export function previewOpenOrders(orders: ReviewOpenOrder[], expanded: boolean, limit = OPEN_ORDERS_PREVIEW): ReviewOpenOrder[] {
	return expanded ? orders : orders.slice(0, limit);
}

/** Nothing left to review. */
export function reviewIsEmpty(r: Pick<MerchantReview, 'suggestions_count' | 'open_orders_count'>): boolean {
	return r.suggestions_count === 0 && r.open_orders_count === 0;
}

/** Suggestions that "confirm all" confirms: those without a competing suggestion. */
export function unambiguousCount(r: Pick<MerchantReview, 'suggestions'>): number {
	return r.suggestions.filter((s) => !s.conflict).length;
}

/** The review without the given suggestions (after they were confirmed). Pass no ids to drop all. */
export function withoutSuggestions(r: MerchantReview, linkIds?: number[]): MerchantReview {
	const drop = linkIds ? new Set(linkIds) : null;
	const suggestions = r.suggestions.filter((s) => drop !== null && !drop.has(s.link_id));
	return { ...r, suggestions, suggestions_count: suggestions.length };
}

/** The review after a transaction was linked to an open order: the order is done, the booking is no candidate any more. */
export function withLinkedOrder(r: MerchantReview, orderId: number, transactionId: number): MerchantReview {
	const known = r.open_orders.some((o) => o.order.id === orderId);
	const open_orders = r.open_orders
		.filter((o) => o.order.id !== orderId)
		.map((o) => ({ ...o, candidates: o.candidates.filter((c) => c.id !== transactionId) }));
	return { ...r, open_orders, open_orders_count: Math.max(0, r.open_orders_count - (known ? 1 : 0)) };
}
