import { describe, expect, it } from 'vitest';
import { budgetNote, carried, groupBudgets, progress } from '#lib/budgets/budgets.ts';
import type { Budget, Category, Kind } from '#lib/types.ts';

const category = (id: number, name: string, children: Category[] = [], kind: Kind = 'expense'): Category => ({
	id,
	name,
	parent_id: null,
	kind,
	sort_order: id,
	children
});

const budget = (category_id: number, amount: string): Budget => ({
	category_id,
	name: String(category_id),
	parent_id: null,
	amount,
	carry_over: false,
	carried: '0.00',
	available: amount,
	spent: '0.00',
	private_spent: '0.00'
});

describe('progress', () => {
	it('shows what is left, to the cent', () => {
		expect(progress('0.10', '0.30')).toMatchObject({ left: 0.2, over: false });
		expect(progress('100.00', '100.00')).toEqual({ left: 0, over: false, pct: 100 });
	});

	it('marks overspending and keeps the bar within bounds', () => {
		expect(progress('150.00', '100.00')).toEqual({ left: -50, over: true, pct: 100 });
		// Refunds can outweigh the spending
		expect(progress('-10.00', '100.00')).toEqual({ left: 110, over: false, pct: 0 });
	});

	it('shows the excess when nothing or less than nothing is available', () => {
		expect(progress('0.00', '0.00')).toEqual({ left: 0, over: false, pct: 0 });
		expect(progress('0.00', '-20.00')).toEqual({ left: -20, over: true, pct: 100 });
		expect(progress('5.00', '0.00')).toEqual({ left: -5, over: true, pct: 100 });
		expect(progress('-30.00', '-20.00')).toEqual({ left: 10, over: false, pct: 0 });
	});
});

describe('carried', () => {
	it('splits the sign from the amount and leaves out zero', () => {
		expect(carried(budget(1, '10'))).toBeNull();
		expect(carried({ ...budget(1, '10'), carried: '45.10' })).toEqual({ negative: false, value: 45.1 });
		expect(carried({ ...budget(1, '10'), carried: '-45.10' })).toEqual({ negative: true, value: 45.1 });
	});
});

describe('groupBudgets', () => {
	const tree = [category(1, 'A', [category(2, 'a'), category(3, 'b')]), category(4, 'B'), category(5, 'C', [category(6, 'c')])];

	it('follows the tree and keeps main categories with only sub budgets', () => {
		const groups = groupBudgets([budget(6, '1'), budget(1, '10'), budget(3, '4')], tree);
		expect(groups.map((g) => [g.main.id, g.index, g.own?.category_id, g.subs.map((b) => b.category_id)])).toEqual([
			[1, 0, 1, [3]],
			[5, 2, undefined, [6]]
		]);
	});

	it('notices sub budgets above the main one', () => {
		expect(groupBudgets([budget(1, '10'), budget(2, '6'), budget(3, '4')], tree)[0].subsExceed).toBe(false);
		expect(groupBudgets([budget(1, '10'), budget(2, '6'), budget(3, '4.01')], tree)[0].subsExceed).toBe(true);
		expect(groupBudgets([budget(2, '6')], tree)[0].subsExceed).toBe(false);
	});
});

describe('budgetNote', () => {
	const source = category(1, 'A', [category(2, 'Same')]);
	const target = category(3, 'B', [category(4, 'same')]);
	const income = category(5, 'In', [], 'income');

	it('says when budgets are added up', () => {
		expect(budgetNote('merge', source, target, new Set([1, 3])).combined).toBe(true);
		expect(budgetNote('merge', source, target, new Set([2, 4])).combined).toBe(true);
		expect(budgetNote('merge', source, target, new Set([1, 4])).combined).toBe(false);
		expect(budgetNote('move', source, target, new Set([1, 3])).combined).toBe(false);
	});

	it('says when a budget stops counting', () => {
		expect(budgetNote('move', source, income, new Set([2]))).toEqual({ combined: false, ignored: true });
		expect(budgetNote('merge', source, income, new Set([1, 5]))).toEqual({ combined: false, ignored: true });
		expect(budgetNote('move', source, income, new Set([3])).ignored).toBe(false);
	});
});
