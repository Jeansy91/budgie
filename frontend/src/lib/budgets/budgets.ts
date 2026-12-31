/** Pure helpers for the budget pages. Amounts are compared in whole cents. */
import { findNameConflict } from '#lib/categories/categories.ts';
import type { Budget, Category } from '#lib/types.ts';

const cents = (value: string | number) => Math.round(Number(value) * 100);

export interface Progress {
	/** Amount still available, negative when overspent */
	left: number;
	over: boolean;
	/** Width of the bar, 0 to 100 */
	pct: number;
}

export function progress(spent: string | number, amount: string | number): Progress {
	const [used, budget] = [cents(spent), cents(amount)];
	const left = (budget - used) / 100;
	const share = budget > 0 ? (used / budget) * 100 : used > 0 ? 100 : 0;
	return { left, over: left < 0, pct: Math.min(100, Math.max(0, share)) };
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

/** Budgets grouped by main category, in the order of the category tree. */
export function groupBudgets(budgets: Budget[], tree: Category[]): BudgetGroup[] {
	const byId = new Map(budgets.map((b) => [b.category_id, b]));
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
	budgeted: ReadonlySet<number>
): { combined: boolean; ignored: boolean } {
	const has = [source, ...source.children].some((c) => budgeted.has(c.id));
	const ignored = has && target.kind !== 'expense';
	const both = (a: Category, b: Category | undefined) => !!b && budgeted.has(a.id) && budgeted.has(b.id);
	const combined =
		action === 'merge' &&
		target.kind === 'expense' &&
		(both(source, target) || source.children.some((c) => both(c, findNameConflict(target, c))));
	return { combined, ignored };
}
