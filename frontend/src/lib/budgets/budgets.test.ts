import { describe, expect, it } from 'vitest';
import { budgetNote, carried, groupBudgets, progress, transactionsLink } from '#lib/budgets/budgets.ts';
import type { Budget, BudgetPeriod, Category, Kind } from '#lib/types.ts';

const category = (id: number, name: string, children: Category[] = [], kind: Kind = 'expense'): Category => ({
	id,
	name,
	parent_id: null,
	kind,
	sort_order: id,
	children
});

const budget = (category_id: number, amount: string, period: BudgetPeriod = 'month'): Budget => ({
	category_id,
	name: String(category_id),
	parent_id: null,
	period,
	amount,
	carry_over: false,
	carried: '0.00',
	available: amount,
	spent: '0.00',
	private_spent: '0.00',
	leaves_out_yearly: false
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
		const groups = groupBudgets([budget(6, '1'), budget(1, '10'), budget(3, '4')], tree, 'month');
		expect(groups.map((g) => [g.main.id, g.index, g.own?.category_id, g.subs.map((b) => b.category_id)])).toEqual([
			[1, 0, 1, [3]],
			[5, 2, undefined, [6]]
		]);
	});

	it('notices sub budgets above the main one', () => {
		expect(groupBudgets([budget(1, '10'), budget(2, '6'), budget(3, '4')], tree, 'month')[0].subsExceed).toBe(false);
		expect(groupBudgets([budget(1, '10'), budget(2, '6'), budget(3, '4.01')], tree, 'month')[0].subsExceed).toBe(true);
		expect(groupBudgets([budget(2, '6')], tree, 'month')[0].subsExceed).toBe(false);
	});
});

describe('budgets of different periods', () => {
	const tree = [category(1, 'A', [category(2, 'a'), category(3, 'b')])];
	const budgets = [budget(1, '10'), budget(2, '600', 'year'), budget(3, '4')];

	it('groups each period on its own and compares only within it', () => {
		const [month] = groupBudgets(budgets, tree, 'month');
		expect([month.own?.category_id, month.subs.map((b) => b.category_id), month.subsExceed]).toEqual([1, [3], false]);
		const [year] = groupBudgets(budgets, tree, 'year');
		expect([year.own, year.subs.map((b) => b.category_id), year.subsExceed]).toEqual([undefined, [2], false]);
		expect(groupBudgets([budget(1, '10', 'year'), budget(2, '11', 'year')], tree, 'year')[0].subsExceed).toBe(true);
	});

	it('links yearly budgets to the transactions of all months', () => {
		expect(transactionsLink(budget(3, '4'), '2026-11')).toBe('/transactions?month=2026-11&category_id=3');
		expect(transactionsLink(budget(2, '6', 'year'), '2026-11')).toBe('/transactions?month=all&category_id=2');
	});
});

describe('budgetNote', () => {
	const source = category(1, 'A', [category(2, 'Same')]);
	const target = category(3, 'B', [category(4, 'same')]);
	const income = category(5, 'In', [], 'income');

	const monthly = (...ids: number[]) => new Map<number, BudgetPeriod>(ids.map((id) => [id, 'month']));

	it('says when budgets are added up', () => {
		expect(budgetNote('merge', source, target, monthly(1, 3)).combined).toBe(true);
		expect(budgetNote('merge', source, target, monthly(2, 4)).combined).toBe(true);
		expect(budgetNote('merge', source, target, monthly(1, 4)).combined).toBe(false);
		expect(budgetNote('move', source, target, monthly(1, 3)).combined).toBe(false);
	});

	it('says when the budget of the target applies because the periods differ', () => {
		const periods = new Map<number, BudgetPeriod>([
			[1, 'month'],
			[3, 'year']
		]);
		expect(budgetNote('merge', source, target, periods)).toEqual({ combined: false, targetApplies: true, ignored: false });
		expect(budgetNote('move', source, target, periods).targetApplies).toBe(false);
		periods.set(2, 'year').set(4, 'year');
		expect(budgetNote('merge', source, target, periods)).toMatchObject({ combined: true, targetApplies: true });
		expect(budgetNote('merge', source, target, monthly(1, 3)).targetApplies).toBe(false);
	});

	it('says when a budget stops counting', () => {
		expect(budgetNote('move', source, income, monthly(2))).toEqual({ combined: false, targetApplies: false, ignored: true });
		expect(budgetNote('merge', source, income, monthly(1, 5))).toEqual({ combined: false, targetApplies: false, ignored: true });
		expect(budgetNote('move', source, income, monthly(3)).ignored).toBe(false);
	});
});
