import type { MerchantImportResult, Transaction, TransactionOrderLink } from './types';

type Named = Pick<Transaction, 'custom_name' | 'linked_merchant' | 'payee' | 'booking_text'>;

/** Default match pattern of a new merchant account (the backend applies the same defaults). */
export const DEFAULT_PATTERNS = { amazon: 'amazon|amzn', paypal: 'paypal' } as const;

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

/** Name for the avatar: the real merchant, not "PayPal Europe S.a.r.l." */
export function avatarName(tx: Pick<Transaction, 'linked_merchant' | 'payee' | 'booking_text'>): string {
	return tx.linked_merchant || tx.payee || tx.booking_text;
}

/** Real merchant of the confirmed links of a transaction (the first one if there are several). */
export function linkedMerchant(links: TransactionOrderLink[]): string | null {
	return links.find((l) => l.status === 'confirmed' && l.order.counterparty)?.order.counterparty ?? null;
}

/** Headline of the order section: PayPal payments are not "orders". */
export function orderSectionTitleKey(links: TransactionOrderLink[]): 'orders.title' | 'orders.titlePaypal' {
	return links.length > 0 && links.every((l) => l.order.merchant_kind === 'paypal') ? 'orders.titlePaypal' : 'orders.title';
}
