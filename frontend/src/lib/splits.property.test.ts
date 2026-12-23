import fc from 'fast-check';
import { describe, it } from 'vitest';
import {
	aggregate,
	assignRest,
	emptyRow,
	fillFirst,
	fromCents,
	inputText,
	parseAmount,
	problem,
	remaining,
	sumRows,
	toggleSign,
	toCents,
	toShares
} from './splits';

const cents = fc.integer({ min: -999_999_999, max: 999_999_999 });
const decimal = fc.constantFrom(',' as const, '.' as const);
const rows = fc
	.array(fc.record({ cents, category_id: fc.integer({ min: 1, max: 5 }) }), { maxLength: 30 })
	.map((list) => list.map((r, key) => ({ ...emptyRow(key, r.category_id), name: 'x', amount: inputText(r.cents, ',') })));

describe('parseAmount (properties)', () => {
	it('never throws and returns null or a safe integer', () => {
		fc.assert(
			fc.property(fc.string({ unit: 'binary' }), (s) => {
				const v = parseAmount(s);
				return v === null || Number.isSafeInteger(v);
			})
		);
	});

	it('round-trips typed text and API strings', () => {
		fc.assert(
			fc.property(cents, decimal, (c, d) => parseAmount(inputText(c, d)) === c && toCents(fromCents(c)) === c),
			{ numRuns: 500 }
		);
	});

	it('reads grouped German and English notation', () => {
		fc.assert(
			fc.property(cents, (c) =>
				['de-DE', 'en-GB'].every((locale) => parseAmount(new Intl.NumberFormat(locale, { minimumFractionDigits: 2 }).format(c / 100)) === c)
			)
		);
	});
});

describe('toggleSign (properties)', () => {
	it('negates the amount and is its own inverse', () => {
		fc.assert(
			fc.property(cents, decimal, (c, d) => {
				const text = inputText(c, d);
				return parseAmount(toggleSign(text)) === (c === 0 ? 0 : -c) && toggleSign(toggleSign(text)) === text;
			})
		);
	});

	it('never throws', () => {
		fc.assert(fc.property(fc.string({ unit: 'binary' }), (s) => typeof toggleSign(s) === 'string'));
	});
});

describe('rows (properties)', () => {
	it('assigning the rest always closes the difference and keeps the other rows', () => {
		fc.assert(
			fc.property(rows, cents, decimal, (list, total, d) => {
				const out = assignRest(total, list, 1000, d);
				return remaining(total, out) === 0 && list.every((r, i) => out[i].amount === r.amount);
			})
		);
	});

	it('the first row closes the difference whenever something is left for it', () => {
		fc.assert(
			fc.property(rows, cents, (list, total) => {
				const out = fillFirst(total, list, ',');
				const left = total - sumRows(list.slice(1));
				return list.length === 0 || (left > 0 ? remaining(total, out) === 0 : out[0].amount === '');
			})
		);
	});

	it('rows without a problem have API shares that sum exactly to the total', () => {
		fc.assert(
			fc.property(rows, cents, fc.constantFrom(1 as const, -1 as const), (list, total, sign) => {
				const closed = assignRest(total, list, 1000, ',').map((r) => ({ ...r, category_id: r.category_id ?? 1 }));
				if (problem('split', total, closed) !== null) return true;
				return toShares(closed, sign).reduce((sum, s) => sum + toCents(s.amount), 0) === total * sign;
			})
		);
	});

	it('aggregating keeps the total, one non-zero entry per category', () => {
		fc.assert(
			fc.property(fc.array(fc.record({ category_id: fc.option(fc.integer({ min: 1, max: 4 })), cents })), (items) => {
				const out = aggregate(items);
				const total = (l: { cents: number }[]) => l.reduce((s, i) => s + i.cents, 0);
				return total(out) === total(items) && out.every((o) => o.cents !== 0) && new Set(out.map((o) => o.category_id)).size === out.length;
			})
		);
	});
});
