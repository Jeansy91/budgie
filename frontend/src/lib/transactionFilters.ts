/** Filters of the transaction list: reading them from the page URL, and the sums of the direction tiles. */
import { currentMonth } from '#lib/format.ts';

/** Money in, money out, or both ('') */
export type Direction = '' | 'in' | 'out';

/** `month` URL value for "all months"; only used in the page URL, never sent to the API. */
export const ALL_MONTHS = 'all';

const MONTH = /^\d{4}-(0[1-9]|1[0-2])$/;

/**
 * Initial month ("YYYY-MM", '' = all months). A URL without any parameters starts with the current month;
 * a URL with other filters but no month (links such as `?account_id=1`) covers all months.
 */
export function parseMonth(params: Pick<URLSearchParams, 'get' | 'size'>, current: string = currentMonth()): string {
	const month = params.get('month');
	if (month === null) return params.size === 0 ? current : '';
	// 'all' and invalid values both mean all months
	return MONTH.test(month) ? month : '';
}

/** Unknown values from a stale link are ignored, the API would reject them. */
export function parseDirection(params: Pick<URLSearchParams, 'get'>): Direction {
	const direction = params.get('direction');
	return direction === 'in' || direction === 'out' ? direction : '';
}

/** Balance of money in and money out (negative), rounded to cents. */
export function netSum(sumIn: string | number, sumOut: string | number): number {
	// "|| 0" turns -0 into 0, which would otherwise be shown as "-0,00 €"
	return Math.round((Number(sumIn) + Number(sumOut)) * 100) / 100 || 0;
}
