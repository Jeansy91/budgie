/** Pure helpers for the yearly overview. */
import { number } from '#lib/format.ts';

/** Strongest tint of a month cell in percent. Text keeps a contrast of at least 4.5:1 on it (see the test). */
export const MAX_HEAT = 30;

/** Tint of a month cell in percent, relative to the largest amount of its row. Nothing at or below zero. */
export function heat(amount: string | null, amounts: (string | null)[]): number {
	const value = Number(amount ?? 0);
	if (value <= 0) return 0;
	const max = Math.max(...amounts.map((a) => Number(a ?? 0)));
	return Math.round((value / max) * MAX_HEAT);
}

/** Whole euros without the currency sign, for narrow cells. */
export const wholeEuros = (value: string | number) =>
	// "|| 0" turns -0 into 0, which would otherwise be shown as "-0"
	number(Math.round(Number(value)) || 0, { maximumFractionDigits: 0 });

/**
 * The month the history of a category ends with so that it shows `year`: its December, for the running
 * year the current month. A year to come keeps the month of the page.
 */
export function historyMonth(year: number, current: string, month: string): string {
	const thisYear = Number(current.slice(0, 4));
	if (year > thisYear) return month;
	return year < thisYear ? `${year}-12` : current;
}
