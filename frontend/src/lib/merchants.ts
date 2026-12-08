import type { MerchantImportResult, Transaction, TransactionOrderLink } from './types';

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
