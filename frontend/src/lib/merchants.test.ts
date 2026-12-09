import { describe, expect, it } from 'vitest';
import {
	avatarName,
	hasAlias,
	importStats,
	linkedMerchant,
	orderSearchAmount,
	orderSectionTitleKey,
	showOrderSection,
	showsViaMerchant,
	sortLinks,
	txName
} from './merchants';
import type { MerchantImportResult, Transaction, TransactionOrderLink } from './types';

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

const named = (o: Partial<Pick<Transaction, 'custom_name' | 'linked_merchant' | 'payee' | 'booking_text'>> = {}) => ({
	custom_name: null,
	linked_merchant: null,
	payee: 'PayPal Europe S.a.r.l. et Cie S.C.A',
	booking_text: 'Lastschrift',
	...o
});

describe('txName', () => {
	it('prefers the own name, then the real merchant, then the payee', () => {
		expect(txName(named())).toBe('PayPal Europe S.a.r.l. et Cie S.C.A');
		expect(txName(named({ linked_merchant: 'Muster Shop GmbH' }))).toBe('Muster Shop GmbH');
		expect(txName(named({ linked_merchant: 'Muster Shop GmbH', custom_name: 'Kaffeemaschine' }))).toBe('Kaffeemaschine');
		expect(txName(named({ payee: '' }))).toBe('Lastschrift');
	});
});

describe('merchant display flags', () => {
	it('shows the via hint only when the merchant is the displayed name', () => {
		expect(showsViaMerchant(named())).toBe(false);
		expect(showsViaMerchant(named({ linked_merchant: 'Muster Shop GmbH' }))).toBe(true);
		expect(showsViaMerchant(named({ linked_merchant: 'Muster Shop GmbH', custom_name: 'Kaffee' }))).toBe(false);
	});
	it('moves the original payee to the second line for any alias', () => {
		expect(hasAlias(named())).toBe(false);
		expect(hasAlias(named({ linked_merchant: 'Muster Shop GmbH' }))).toBe(true);
		expect(hasAlias(named({ custom_name: 'Kaffee' }))).toBe(true);
	});
	it('colors the avatar by the real merchant', () => {
		expect(avatarName(named({ linked_merchant: 'Muster Shop GmbH' }))).toBe('Muster Shop GmbH');
		expect(avatarName(named({ custom_name: 'Kaffee' }))).toBe('PayPal Europe S.a.r.l. et Cie S.C.A');
	});
});

describe('linkedMerchant and section title', () => {
	const paypal = (id: number, status: TransactionOrderLink['status'], counterparty: string | null) =>
		({ link_id: id, status, order: { merchant_kind: 'paypal', counterparty } }) as TransactionOrderLink;
	const amazon = { link_id: 9, status: 'confirmed', order: { merchant_kind: 'amazon', counterparty: null } } as TransactionOrderLink;

	it('takes the merchant of the first confirmed link that has one', () => {
		expect(linkedMerchant([paypal(1, 'suggested', 'Beispiel Versand'), amazon])).toBeNull();
		expect(linkedMerchant([amazon, paypal(2, 'confirmed', 'Muster Shop GmbH')])).toBe('Muster Shop GmbH');
		expect(linkedMerchant([])).toBeNull();
	});
	it('calls PayPal-only sections payments', () => {
		expect(orderSectionTitleKey([])).toBe('orders.title');
		expect(orderSectionTitleKey([paypal(1, 'confirmed', 'x')])).toBe('orders.titlePaypal');
		expect(orderSectionTitleKey([paypal(1, 'confirmed', 'x'), amazon])).toBe('orders.title');
	});
});
