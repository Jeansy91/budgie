/** Pure helpers for the report "fixed costs". */
import { money, monthLabel } from '#lib/format.ts';
import { t } from '#lib/i18n/index.svelte.ts';
import type { RecurringItem } from '#lib/types.ts';

const cents = (value: string | number) => Math.round(Number(value) * 100);

/** The items with the choices applied that the server does not know of yet, by transaction. */
export function withChoices(items: RecurringItem[], choices: ReadonlyMap<number, boolean>): RecurringItem[] {
	return items.map((item) => {
		const hidden = choices.get(item.transaction_id);
		return hidden === undefined ? item : { ...item, hidden };
	});
}

/** Per month and price rises, over the items that are not hidden. */
export function totals(items: RecurringItem[]): { perMonth: number; priceRises: number } {
	const shown = items.filter((i) => !i.hidden);
	return {
		perMonth: shown.reduce((sum, i) => sum + cents(i.monthly_amount), 0) / 100,
		priceRises: shown.filter((i) => i.price_change && cents(i.price_change.now) > cents(i.price_change.before)).length
	};
}

/** Fixed costs as a share of the average income, null without an income. Can be above 1. */
export function incomeShare(perMonth: number, income: string | null): number | null {
	return Number(income) > 0 ? perMonth / Number(income) : null;
}

/** "2,00 € more expensive since March 2026", in the language of the UI. */
export function priceSentence({ before, now, since }: NonNullable<RecurringItem['price_change']>): string {
	const difference = (cents(now) - cents(before)) / 100;
	return t(difference > 0 ? 'reports.priceUp' : 'reports.priceDown', {
		amount: money(Math.abs(difference)),
		month: monthLabel(since.slice(0, 7))
	});
}

/** The transaction list of all months with the payments of this payee from the account of the series. */
export function paymentsLink({ search, account_id }: Pick<RecurringItem, 'search' | 'account_id'>): string {
	return `/transactions?${new URLSearchParams({ month: 'all', q: search, account_id: String(account_id) })}`;
}
