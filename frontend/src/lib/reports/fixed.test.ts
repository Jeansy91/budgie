import { expect, it } from 'vitest';
import { incomeShare, paymentsLink, priceSentence, totals, withChoices } from '#lib/reports/fixed.ts';
import type { RecurringItem } from '#lib/types.ts';

const item = (id: number, monthly: string, more: Partial<RecurringItem> = {}): RecurringItem => ({
	transaction_id: id,
	name: `Verein ${id}`,
	search: `Verein ${id}`,
	category_id: null,
	category_name: null,
	main_category_id: null,
	rhythm: 'monthly',
	amount: monthly,
	monthly_amount: monthly,
	last_date: '2026-11-03',
	count: 3,
	account_id: 1,
	price_change: null,
	hidden: false,
	...more
});
const change = (before: string, now: string) => ({ before, now, since: '2026-03-03' });

it('totals leave hidden items out and add up in cents', () => {
	const items = [
		item(1, '0.10', { price_change: change('0.05', '0.10') }),
		item(2, '0.20', { price_change: change('0.30', '0.20') }),
		item(3, '99.00', { hidden: true, price_change: change('1', '99') })
	];
	expect(totals(items)).toEqual({ perMonth: 0.3, priceRises: 1 });
	expect(totals([])).toEqual({ perMonth: 0, priceRises: 0 });
});

it('withChoices overrides what the server said', () => {
	const items = [item(1, '1.00'), item(2, '2.00', { hidden: true })];
	const chosen = withChoices(
		items,
		new Map([
			[1, true],
			[2, false]
		])
	);
	expect(chosen.map((i) => i.hidden)).toEqual([true, false]);
	expect(items.map((i) => i.hidden)).toEqual([false, true]);
});

it('incomeShare needs an income', () => {
	expect(incomeShare(500, '2000.00')).toBe(0.25);
	expect(incomeShare(500, null)).toBeNull();
	expect(incomeShare(500, '0.00')).toBeNull();
});

it('priceSentence says which way the price went', () => {
	expect(priceSentence(change('9.99', '11.99'))).toMatch(/2[.,]00.*(teurer|more expensive)|(teurer|more expensive).*2[.,]00/);
	expect(priceSentence(change('11.99', '9.99'))).toMatch(/günstiger|cheaper/);
	expect(priceSentence(change('9.99', '11.99'))).toContain('2026');
});

it('paymentsLink searches all months of the account', () => {
	const link = new URL(paymentsLink({ search: 'Müller & Co', account_id: 7 }), 'http://localhost');
	expect(link.pathname).toBe('/transactions');
	expect(Object.fromEntries(link.searchParams)).toEqual({ month: 'all', q: 'Müller & Co', account_id: '7' });
});
