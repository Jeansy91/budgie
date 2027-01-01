/** Pure helpers for the reports page: chart maths, comparison and links. */
import { money, percent } from '#lib/format.ts';
import { t } from '#lib/i18n/index.svelte.ts';
import type { Category, CategoryReportMonth, Overview } from '#lib/types.ts';

const cents = (value: string | number) => Math.round(Number(value) * 100);

export interface Scale {
	/** Top of the axis, the last tick */
	max: number;
	/** From zero in equal, round steps */
	ticks: number[];
}

/** An axis from zero that covers all values, with at most `lines` grid lines above zero. */
export function niceScale(values: (string | number | null)[], lines = 4): Scale {
	const top = Math.max(0, ...values.map((v) => Number(v ?? 0)));
	// Without anything to show the axis still needs a height
	// Steps below one euro would only repeat the same labels
	const raw = Math.max(1, (top > 0 ? top : 100) / lines);
	const power = 10 ** Math.floor(Math.log10(raw));
	const step = [1, 2, 2.5, 5, 10].map((f) => f * power).find((s) => s >= raw * (1 - 1e-9))!;
	const count = Math.max(1, Math.ceil((top > 0 ? top : 100) / step - 1e-9));
	const ticks = Array.from({ length: count + 1 }, (_, i) => i * step);
	return { max: ticks[count], ticks };
}

/** Height on the axis in percent. Missing and negative values sit at zero. */
export function height(value: string | number | null, max: number): number {
	return max > 0 ? Math.min(100, Math.max(0, (Number(value ?? 0) / max) * 100)) : 0;
}

/**
 * SVG path of a step line in a box of `values.length` × 100 (y downwards): one unit per month,
 * joined where the amount changes, broken where there is none.
 */
export function stepPath(values: (string | null)[], max: number): string {
	let path = '';
	let previous: number | null = null;
	values.forEach((value, i) => {
		if (value === null) {
			previous = null;
			return;
		}
		const y = Math.round((100 - height(value, max)) * 100) / 100;
		if (previous === null) path += `M${i} ${y}`;
		else if (previous !== y) path += `V${y}`;
		path += `H${i + 1}`;
		previous = y;
	});
	return path;
}

export interface Change {
	direction: 'more' | 'less' | 'same';
	/** Absolute difference */
	difference: number;
	/** Difference as a share of the earlier amount, null when that is zero or negative */
	ratio: number | null;
}

/** How `current` compares with `previous`. */
export function change(current: string | number, previous: string | number): Change {
	const [now, before] = [cents(current), cents(previous)];
	const difference = Math.abs(now - before);
	return {
		direction: now > before ? 'more' : now < before ? 'less' : 'same',
		difference: difference / 100,
		ratio: before > 0 ? difference / before : null
	};
}

/** "12 € more than a year before (+3 %)", in the language of the UI. */
export function changeSentence({ direction, difference, ratio }: Change): string {
	if (direction === 'same') return t('reports.same');
	const params = { amount: money(difference), percent: percent(ratio) };
	if (ratio === null) return t(direction === 'more' ? 'reports.more' : 'reports.less', params);
	return t(direction === 'more' ? 'reports.morePercent' : 'reports.lessPercent', params);
}

/** Share of a positive total, 0 to 1. */
export function share(amount: string | number, total: string | number): number {
	return Number(total) > 0 ? Math.min(1, Math.max(0, Number(amount) / Number(total))) : 0;
}

/** Whether any month has a figure under `key`. */
export function hasValues(months: CategoryReportMonth[], key: 'previous' | 'budget'): boolean {
	return months.some((m) => m[key] !== null);
}

/** The category with this ID from the URL, if it has a report (transfers have none). */
export function findCategory(tree: Category[], id: string | null): { category: Category; index: number } | null {
	for (const [index, main] of tree.entries()) {
		if (main.kind === 'transfer') continue;
		const category = [main, ...main.children].find((c) => String(c.id) === id);
		if (category) return { category, index };
	}
	return null;
}

/** The largest expense category of the month, else the first expense category (else any with a report). */
export function defaultCategory(tree: Category[], largest: Overview['expense_categories']): number | null {
	const top = largest.find((c) => c.category_id !== null && Number(c.amount) > 0);
	if (top && findCategory(tree, String(top.category_id))) return top.category_id;
	const first = tree.find((c) => c.kind === 'expense') ?? tree.find((c) => c.kind !== 'transfer');
	return first?.id ?? null;
}

/** The transaction list of a category in one month, or in all months with a search for a payee. */
export function transactionsLink(categoryId: number, month: string, accountId: string, payee = ''): string {
	const query = new URLSearchParams({ month, category_id: String(categoryId) });
	if (accountId) query.set('account_id', accountId);
	if (payee) query.set('q', payee);
	return `/transactions?${query}`;
}
