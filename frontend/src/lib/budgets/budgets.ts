/** Pure helpers for the budget pages. Amounts are compared in whole cents. */
import { findNameConflict } from '#lib/categories/categories.ts';
import type { Budget, BudgetPeriod, Category } from '#lib/types.ts';

const cents = (value: string | number) => Math.round(Number(value) * 100);

export interface Progress {
	/** Amount still available, negative when overspent */
	left: number;
	over: boolean;
	/** Width of the bar, 0 to 100 */
	pct: number;
}

export function progress(spent: string | number, available: string | number): Progress {
	const [used, budget] = [cents(spent), cents(available)];
	const left = (budget - used) / 100;
	// With nothing or less than nothing available, any excess fills the bar
	const share = budget > 0 ? (used / budget) * 100 : left < 0 ? 100 : 0;
	return { left, over: left < 0, pct: Math.min(100, Math.max(0, share)) };
}

/** What a budget carries from earlier months, null when there is nothing to show. */
export function carried(budget: Budget): { negative: boolean; value: number } | null {
	const value = cents(budget.carried);
	return value === 0 ? null : { negative: value < 0, value: Math.abs(value) / 100 };
}

export interface BudgetGroup {
	main: Category;
	/** Position of the main category in the tree, which decides its color */
	index: number;
	/** Budget of the main category itself */
	own: Budget | undefined;
	subs: Budget[];
	/** The subcategory budgets add up to more than the one of the main category */
	subsExceed: boolean;
}

/** The transactions behind a budget. The list cannot be filtered by year, so yearly budgets show all months. */
export function transactionsLink(budget: Budget, month: string): string {
	return `/transactions?month=${budget.period === 'year' ? 'all' : month}&category_id=${budget.category_id}`;
}

/** Budgets of one period grouped by main category, in the order of the category tree. */
export function groupBudgets(budgets: Budget[], tree: Category[], period: BudgetPeriod): BudgetGroup[] {
	const byId = new Map(budgets.filter((b) => b.period === period).map((b) => [b.category_id, b]));
	return tree.flatMap((main, index) => {
		const own = byId.get(main.id);
		const subs = main.children.flatMap((c) => byId.get(c.id) ?? []);
		if (!own && !subs.length) return [];
		const subsExceed = !!own && subs.reduce((sum, b) => sum + cents(b.amount), 0) > cents(own.amount);
		return [{ main, index, own, subs, subsExceed }];
	});
}

/** What moving or merging `source` into `target` means for budgets. */
export function budgetNote(
	action: 'move' | 'merge',
	source: Category,
	target: Category,
	budgeted: ReadonlyMap<number, BudgetPeriod>
): { combined: boolean; targetApplies: boolean; ignored: boolean } {
	const has = [source, ...source.children].some((c) => budgeted.has(c.id));
	const ignored = has && target.kind !== 'expense';
	// Categories with a budget on both sides of a merge
	const pairs =
		action === 'merge' && target.kind === 'expense'
			? [[source, target] as const, ...source.children.map((c) => [c, findNameConflict(target, c)] as const)].flatMap(([a, b]) => {
					const [from, to] = [budgeted.get(a.id), b && budgeted.get(b.id)];
					return from && to ? [{ same: from === to }] : [];
				})
			: [];
	return { combined: pairs.some((p) => p.same), targetApplies: pairs.some((p) => !p.same), ignored };
}
