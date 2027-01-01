import { describe, expect, it } from 'vitest';
import {
	change,
	defaultCategory,
	findCategory,
	hasValues,
	height,
	niceScale,
	share,
	stepPath,
	transactionsLink
} from '#lib/reports/reports.ts';
import type { Category } from '#lib/types.ts';

const category = (id: number, kind: Category['kind'], children: Category[] = []) => ({ id, kind, name: `c${id}`, children }) as Category;
const tree = [category(1, 'income'), category(2, 'expense', [category(3, 'expense')]), category(4, 'transfer', [category(5, 'transfer')])];

describe('niceScale', () => {
	it('uses round steps from zero', () => {
		expect(niceScale(['380.00', '120', null])).toEqual({ max: 400, ticks: [0, 100, 200, 300, 400] });
		expect(niceScale(['401'])).toEqual({ max: 600, ticks: [0, 200, 400, 600] });
		expect(niceScale([2400])).toEqual({ max: 3000, ticks: [0, 1000, 2000, 3000] });
	});
	it('has a height without positive values', () => {
		expect(niceScale([])).toEqual({ max: 100, ticks: [0, 25, 50, 75, 100] });
		expect(niceScale(['-20', null]).max).toBe(100);
	});
	it('covers the largest value with at most four grid lines', () => {
		for (const top of [0.01, 1, 7, 99.99, 100, 101, 1234.56, 98765, 1e9]) {
			const { max, ticks } = niceScale([top]);
			expect(max).toBeGreaterThanOrEqual(top);
			expect(ticks.length).toBeLessThanOrEqual(5);
			expect(ticks[0]).toBe(0);
		}
	});
});

it('height keeps negative and missing values at zero', () => {
	expect(height('50', 200)).toBe(25);
	expect(height('-10', 200)).toBe(0);
	expect(height(null, 200)).toBe(0);
	expect(height('500', 200)).toBe(100);
	expect(height('1', 0)).toBe(0);
});

it('stepPath follows changes of the amount and breaks at gaps', () => {
	expect(stepPath([null, '100', '100', '150', null, '50'], 200)).toBe('M1 50H2H3V25H4M5 75H6');
	expect(stepPath([null, null], 200)).toBe('');
});

it('change says more, less or the same, and no percentage of nothing', () => {
	expect(change('112.00', '100.00')).toEqual({ direction: 'more', difference: 12, ratio: 0.12 });
	expect(change('75', '100')).toEqual({ direction: 'less', difference: 25, ratio: 0.25 });
	expect(change('0.30', '0.30')).toEqual({ direction: 'same', difference: 0, ratio: 0 });
	expect(change('10', '0')).toEqual({ direction: 'more', difference: 10, ratio: null });
	expect(change('10', '-5')).toEqual({ direction: 'more', difference: 15, ratio: null });
});

it('share stays between 0 and 1', () => {
	expect(share('25', '100')).toBe(0.25);
	expect(share('5', '0')).toBe(0);
	expect(share('200', '100')).toBe(1);
});

it('hasValues counts a zero as a value', () => {
	const month = { month: '2026-11', amount: null, previous: '0.00', budget: null, running: false };
	expect(hasValues([month], 'previous')).toBe(true);
	expect(hasValues([month], 'budget')).toBe(false);
});

it('findCategory finds main and sub categories, but no transfers', () => {
	expect(findCategory(tree, '3')).toMatchObject({ category: { id: 3 }, index: 1 });
	expect(findCategory(tree, '1')).toMatchObject({ index: 0 });
	for (const id of ['4', '5', '99', '', null]) expect(findCategory(tree, id)).toBeNull();
});

it('defaultCategory is the largest expense, else the first expense category', () => {
	const sum = (category_id: number | null, amount: string) => ({ category_id, amount, name: '', count: 1, children: [] });
	expect(defaultCategory(tree, [sum(null, '90'), sum(2, '50')])).toBe(2);
	expect(defaultCategory(tree, [sum(2, '-5')])).toBe(2);
	expect(defaultCategory(tree, [])).toBe(2);
	expect(defaultCategory([tree[0], tree[2]], [])).toBe(1);
	expect(defaultCategory([tree[2]], [])).toBeNull();
});

it('transactionsLink carries category, account and payee', () => {
	expect(transactionsLink(3, '2026-11', '')).toBe('/transactions?month=2026-11&category_id=3');
	expect(transactionsLink(3, 'all', '7', 'Müller & Co')).toBe('/transactions?month=all&category_id=3&account_id=7&q=M%C3%BCller+%26+Co');
});
