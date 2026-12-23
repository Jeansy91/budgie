/**
 * Pure helpers for splitting a transaction and reviewing receipts. All sums are integer cents.
 *
 * The API signs amounts like the transaction (expense negative). The editor shows them "typed":
 * positive numbers are what was paid (or received), "-" is only needed for discounts and returned
 * deposits. `signOf` converts between both.
 */
import type { ReceiptItem, Share } from './types';

/** Largest accepted number of integer digits; keeps every sum a safe integer. */
const MAX_DIGITS = 10;

/** +1 for income, -1 for an expense: typed cents × sign = API cents (and back). */
export const signOf = (txAmount: string): 1 | -1 => (Number(txAmount) < 0 ? -1 : 1);

/** Cents of an API amount string ("-12.50"). */
export const toCents = (amount: string): number => Math.round(Number(amount) * 100);

/** API amount string ("-12.50") of integer cents. */
export function fromCents(cents: number): string {
	const abs = Math.abs(cents);
	return `${cents < 0 ? '-' : ''}${Math.trunc(abs / 100)}.${String(abs % 100).padStart(2, '0')}`;
}

/** Text for an amount field, without grouping: "-12,50" or "-12.50". */
export const inputText = (cents: number, decimal: ',' | '.'): string => fromCents(cents).replace('.', decimal);

/**
 * Parses a typed amount, German or English ("1.234,56", "1,234.56", "-0,5", "12 €"), into cents.
 * Money has at most two decimals, so a single separator before exactly three digits groups thousands.
 * Returns null for anything else.
 */
export function parseAmount(text: string): number | null {
	let s = text.replace(/[\s€]/g, '').replace(/−/g, '-');
	const negative = s.startsWith('-');
	if (negative || s.startsWith('+')) s = s.slice(1);
	let fraction = '';
	const decimals = /[.,](\d{0,2})$/.exec(s);
	if (decimals) {
		fraction = decimals[1];
		const separator = s[decimals.index];
		s = s.slice(0, decimals.index);
		// The decimal separator must differ from the grouping one
		if (s.includes(separator)) return null;
		if (s === '' && fraction === '') return null;
	}
	if (s !== '' && !/^\d+$/.test(s) && !/^[1-9]\d{0,2}(?:(?:\.\d{3})+|(?:,\d{3})+)$/.test(s)) return null;
	if (s === '' && fraction === '') return null;
	const digits = s.replace(/[.,]/g, '').replace(/^0+/, '');
	if (digits.length > MAX_DIGITS) return null;
	const cents = Number(digits || '0') * 100 + Number(fraction.padEnd(2, '0'));
	return negative && cents !== 0 ? -cents : cents;
}

/** Whether the typed text is marked as negative (discount or return). */
export const isNegative = (text: string): boolean => /^\s*[-−]/.test(text);

/** Adds or removes the leading minus, for keypads without that key. Empty text stays empty. */
export function toggleSign(text: string): string {
	const s = text.trim();
	if (s === '') return '';
	return isNegative(s) ? s.slice(1).trim() : `-${s.replace(/^\+/, '')}`;
}

/** One row of the editor. `amount` is the typed text. */
export interface Row {
	/** Stable key for the list */
	key: number;
	/** Description of a share or name of a receipt item */
	name: string;
	quantity: string | null;
	amount: string;
	category_id: number | null;
	/** The category was learned from an earlier receipt */
	learned: boolean;
}

export const emptyRow = (key: number, category_id: number | null = null): Row => ({
	key,
	name: '',
	quantity: null,
	amount: '',
	category_id,
	learned: false
});

/** Sum of the rows in typed cents; unreadable or empty amounts count as 0. */
export const sumRows = (rows: Pick<Row, 'amount'>[]): number => rows.reduce((sum, r) => sum + (parseAmount(r.amount) ?? 0), 0);

/** What is still missing (positive) or too much (negative) compared to `total` typed cents. */
export const remaining = (total: number, rows: Pick<Row, 'amount'>[]): number => total - sumRows(rows);

/** Puts the difference into the last row if its amount is empty, otherwise into a new row. */
export function assignRest(total: number, rows: Row[], key: number, decimal: ',' | '.'): Row[] {
	const rest = remaining(total, rows);
	if (rest === 0) return rows;
	const last = rows.at(-1);
	if (last && last.amount.trim() === '') return [...rows.slice(0, -1), { ...last, amount: inputText(rest, decimal) }];
	return [...rows, { ...emptyRow(key), amount: inputText(rest, decimal) }];
}

/** The first row holds what the other rows leave over; empty if nothing positive is left. */
export function fillFirst(total: number, rows: Row[], decimal: ',' | '.'): Row[] {
	const [first, ...others] = rows;
	if (!first) return rows;
	const rest = remaining(total, others);
	return [{ ...first, amount: rest > 0 ? inputText(rest, decimal) : '' }, ...others];
}

export type Mode = 'split' | 'receipt';

/** Why the rows cannot be saved yet. */
export type Problem = 'fewRows' | 'amount' | 'category' | 'name' | 'difference';

/** The first reason that blocks saving, or null. Shares need a non-zero amount, receipt items a name. */
export function problem(mode: Mode, total: number, rows: Row[]): Problem | null {
	if (rows.length < (mode === 'split' ? 2 : 1)) return 'fewRows';
	for (const r of rows) {
		const cents = parseAmount(r.amount);
		if (cents === null || (mode === 'split' && cents === 0)) return 'amount';
	}
	if (mode === 'receipt' && rows.some((r) => !r.name.trim())) return 'name';
	if (rows.some((r) => r.category_id === null)) return 'category';
	return remaining(total, rows) === 0 ? null : 'difference';
}

/** API shares of valid rows. */
export const toShares = (rows: Row[], sign: 1 | -1): Share[] =>
	rows.map((r) => ({
		category_id: r.category_id,
		amount: fromCents((parseAmount(r.amount) ?? 0) * sign),
		description: r.name.trim()
	}));

export const rowsFromShares = (shares: Share[], sign: 1 | -1, decimal: ',' | '.'): Row[] =>
	shares.map((s, key) => ({
		...emptyRow(key, s.category_id),
		name: s.description,
		amount: inputText(toCents(s.amount) * sign, decimal)
	}));

export const rowsFromItems = (items: ReceiptItem[], sign: 1 | -1, decimal: ',' | '.'): Row[] =>
	items.map((item, key) => ({
		key,
		name: item.name,
		quantity: item.quantity,
		amount: inputText(toCents(item.amount) * sign, decimal),
		category_id: item.category_id,
		learned: item.category_source === 'learned' && item.category_id !== null
	}));

/** Sum per category in cents, in order of first appearance; categories summing to 0 are dropped. */
export function aggregate(items: { category_id: number | null; cents: number }[]): { category_id: number | null; cents: number }[] {
	const sums = new Map<number | null, number>();
	for (const item of items) sums.set(item.category_id, (sums.get(item.category_id) ?? 0) + item.cents);
	return [...sums].filter(([, cents]) => cents !== 0).map(([category_id, cents]) => ({ category_id, cents }));
}

/**
 * Signed cents of the shares the list filters ask for: those in the filtered categories and, with
 * "uncategorized", those without a category.
 */
export const partIn = (shares: Share[], categoryIds: Set<number>, uncategorized = false): number =>
	shares.reduce((sum, s) => sum + ((s.category_id === null ? uncategorized : categoryIds.has(s.category_id)) ? toCents(s.amount) : 0), 0);

/**
 * What a transaction contributes to a sum of the filtered list, in signed cents (the same rule as
 * the sums of the backend): a split counts with the matching shares, everything else in full.
 */
export function countedCents(
	tx: { amount: string; category_source: string | null; splits: Share[] },
	categoryIds: Set<number>,
	uncategorized: boolean
): number {
	const filtered = categoryIds.size > 0 || uncategorized;
	return filtered && tx.category_source === 'split' ? partIn(tx.splits, categoryIds, uncategorized) : toCents(tx.amount);
}

/**
 * The category the edit dialog of a manual entry starts with. A split has no single category: empty
 * means the shares stay, so the dialog only sends a category the user actually chose.
 */
export function editableCategory(tx: { category_id: number | null; category_source: string | null }): number | null {
	return tx.category_source === 'split' ? null : tx.category_id;
}
