import { describe, expect, it } from 'vitest';
import {
	avatarName,
	briefName,
	hasAlias,
	importStats,
	itemsPreview,
	linkedMerchant,
	orderTitle,
	orderSearchAmount,
	orderSectionTitleKey,
	merchantRows,
	nextMerchantName,
	previewOpenOrders,
	reviewIsEmpty,
	showOrderSection,
	showsViaMerchant,
	sortLinks,
	txName,
	unambiguousCount,
	withLinkedOrder,
	withoutSuggestions
} from '#lib/merchants/merchants.ts';
import type {
	MerchantAccount,
	MerchantKind,
	MerchantReview,
	MerchantImportResult,
	ReviewOpenOrder,
	ReviewSuggestion,
	Transaction,
	TransactionBrief,
	TransactionOrderLink
} from '#lib/types.ts';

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
		expect(avatarName(named({ payee: 'VISA BAECKEREI BEISPIEL' }))).toBe('BAECKEREI BEISPIEL');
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

const brief = (id: number, o: Partial<TransactionBrief> = {}) =>
	({ id, payee: '', purpose: '', custom_name: null, ...o }) as TransactionBrief;
const openOrder = (id: number, candidates: TransactionBrief[] = []) => ({ order: { id }, candidates }) as unknown as ReviewOpenOrder;
const suggestion = (id: number, conflict = false) => ({ link_id: id, conflict }) as ReviewSuggestion;
const review = (o: Partial<MerchantReview> = {}): MerchantReview => ({
	suggestions: [suggestion(1), suggestion(2), suggestion(3)],
	open_orders: [openOrder(10, [brief(100), brief(101)]), openOrder(11, [brief(100)]), openOrder(12)],
	suggestions_count: 3,
	open_orders_count: 3,
	...o
});

describe('briefName and orderTitle', () => {
	it('prefers the own name, then payee, then purpose', () => {
		expect(briefName(brief(1, { custom_name: 'Lamp', payee: 'AMAZON', purpose: 'x' }))).toBe('Lamp');
		expect(briefName(brief(1, { payee: 'AMAZON', purpose: 'x' }))).toBe('AMAZON');
		expect(briefName(brief(1, { purpose: 'only purpose' }))).toBe('only purpose');
	});
	it('uses the paid merchant for PayPal and the account otherwise', () => {
		expect(orderTitle({ counterparty: 'Musterladen GmbH', merchant_name: 'PayPal' })).toBe('Musterladen GmbH');
		expect(orderTitle({ counterparty: null, merchant_name: 'Amazon' })).toBe('Amazon');
	});
});

describe('itemsPreview', () => {
	it('shows the first items and counts the rest', () => {
		expect(itemsPreview([1, 2, 3, 4])).toEqual({ shown: [1, 2], more: 2 });
		expect(itemsPreview([1])).toEqual({ shown: [1], more: 0 });
		expect(itemsPreview([])).toEqual({ shown: [], more: 0 });
	});
});

describe('previewOpenOrders', () => {
	const many = Array.from({ length: 15 }, (_, i) => openOrder(i));
	it('cuts the list unless expanded', () => {
		expect(previewOpenOrders(many, false)).toHaveLength(10);
		expect(previewOpenOrders(many, true)).toHaveLength(15);
		expect(previewOpenOrders(many, false, 3)).toHaveLength(3);
	});
});

describe('withoutSuggestions', () => {
	it('drops the given suggestions and updates the count', () => {
		const r = withoutSuggestions(review(), [1, 3]);
		expect(r.suggestions.map((s) => s.link_id)).toEqual([2]);
		expect(r.suggestions_count).toBe(1);
	});
	it('drops all without ids', () => {
		expect(withoutSuggestions(review())).toMatchObject({ suggestions: [], suggestions_count: 0 });
	});
});

describe('withLinkedOrder', () => {
	it('removes the order and the booking from the other candidates', () => {
		const r = withLinkedOrder(review(), 10, 100);
		expect(r.open_orders.map((o) => o.order.id)).toEqual([11, 12]);
		expect(r.open_orders[0].candidates).toEqual([]);
		expect(r.open_orders_count).toBe(2);
	});
	it('keeps the total of a capped list consistent', () => {
		expect(withLinkedOrder(review({ open_orders_count: 250 }), 12, 5).open_orders_count).toBe(249);
		expect(withLinkedOrder(review({ open_orders_count: 250 }), 99, 5).open_orders_count).toBe(250);
	});
});

describe('reviewIsEmpty', () => {
	it('is empty only without suggestions and open orders', () => {
		expect(reviewIsEmpty({ suggestions_count: 0, open_orders_count: 0 })).toBe(true);
		expect(reviewIsEmpty({ suggestions_count: 1, open_orders_count: 0 })).toBe(false);
		expect(reviewIsEmpty({ suggestions_count: 0, open_orders_count: 2 })).toBe(false);
	});
});

describe('unambiguousCount', () => {
	it('counts suggestions without a competing one', () => {
		expect(unambiguousCount({ suggestions: [suggestion(1), suggestion(2, true), suggestion(3, true), suggestion(4)] })).toBe(2);
		expect(unambiguousCount({ suggestions: [suggestion(1, true)] })).toBe(0);
		expect(unambiguousCount({ suggestions: [] })).toBe(0);
	});
});

const merchant = (id: number, kind: MerchantKind, name: string): MerchantAccount => ({
	id,
	kind,
	name,
	match_pattern: kind,
	orders_count: 0,
	linked_count: 0,
	suggested_count: 0,
	last_import_at: null,
	first_order_date: null,
	last_order_date: null
});

describe('merchantRows', () => {
	it('has a placeholder row for every kind without an account', () => {
		expect(merchantRows([]).map((r) => [r.kind, r.merchant])).toEqual([
			['amazon', null],
			['paypal', null]
		]);
	});

	it('has one row per account, grouped by kind', () => {
		const rows = merchantRows([merchant(1, 'paypal', 'PayPal'), merchant(2, 'amazon', 'Amazon'), merchant(3, 'amazon', 'Amazon 2')]);
		expect(rows.map((r) => r.merchant?.id)).toEqual([2, 3, 1]);
	});
});

describe('nextMerchantName', () => {
	it('counts up until the name is free', () => {
		expect(nextMerchantName('amazon', [])).toBe('Amazon');
		expect(nextMerchantName('amazon', [merchant(1, 'amazon', 'amazon'), merchant(2, 'amazon', 'Amazon 2')])).toBe('Amazon 3');
	});
});
