import * as fc from 'fast-check';
import { expect, it } from 'vitest';
import { incomeShare, totals } from '#lib/reports/fixed.ts';
import type { RecurringItem } from '#lib/types.ts';

const items = fc.array(
	fc
		.record({ cents: fc.integer({ min: 0, max: 10_000_000 }), hidden: fc.boolean() })
		.map(({ cents, hidden }) => ({ monthly_amount: (cents / 100).toFixed(2), hidden, price_change: null }) as RecurringItem)
);

it('the total is never negative and does not depend on the order', () => {
	fc.assert(
		fc.property(items, (list) => {
			const { perMonth } = totals(list);
			expect(perMonth).toBeGreaterThanOrEqual(0);
			expect(totals([...list].reverse()).perMonth).toBe(perMonth);
		})
	);
});

it('incomeShare never throws and is null or a number from zero on', () => {
	fc.assert(
		fc.property(fc.nat(), fc.option(fc.string()), (total, income) => {
			const part = incomeShare(total, income);
			expect(part === null || part >= 0).toBe(true);
		})
	);
});
