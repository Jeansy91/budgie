import { describe, expect, it } from 'vitest';
import { importStats, orderSearchAmount, showOrderSection, sortLinks } from './merchants';
import type { MerchantImportResult, TransactionOrderLink } from './types';

const result = (o: Partial<MerchantImportResult> = {}): MerchantImportResult => ({
	orders_total: 5,
	orders_new: 3,
	orders_updated: 2,
	items: 9,
	refunds: 0,
	links_confirmed: 2,
	links_suggested: 1,
	...o
});

const link = (id: number, status: TransactionOrderLink['status']) => ({ link_id: id, status }) as TransactionOrderLink;

describe('importStats', () => {
	it('hides empty counts except new orders', () => {
		expect(importStats(result()).map((s) => s.key)).toEqual(['ordersNew', 'ordersUpdated', 'items', 'linked', 'suggested']);
		expect(importStats(result({ orders_new: 0, orders_updated: 0, items: 0, links_confirmed: 0, links_suggested: 0 }))).toEqual([
			{ key: 'ordersNew', count: 0 }
		]);
	});
	it('includes refunds when present', () => {
		expect(importStats(result({ refunds: 2 })).find((s) => s.key === 'refunds')?.count).toBe(2);
	});
});

describe('showOrderSection', () => {
	it('needs links or merchant accounts', () => {
		expect(showOrderSection({ amount: '-9.99' }, [], 0)).toBe(false);
		expect(showOrderSection({ amount: '-9.99' }, [], 1)).toBe(true);
		expect(showOrderSection({ amount: '-9.99' }, [link(1, 'confirmed')], 0)).toBe(true);
	});
});

describe('orderSearchAmount', () => {
	it('uses the absolute amount with two decimals', () => {
		expect(orderSearchAmount('-12.9')).toBe('12.90');
		expect(orderSearchAmount('abc')).toBe('');
	});
});

describe('sortLinks', () => {
	it('puts confirmed first without mutating', () => {
		const input = [link(1, 'suggested'), link(2, 'confirmed')];
		expect(sortLinks(input).map((l) => l.link_id)).toEqual([2, 1]);
		expect(input[0].link_id).toBe(1);
	});
});
