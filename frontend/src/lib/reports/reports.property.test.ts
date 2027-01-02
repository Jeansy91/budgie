import * as fc from 'fast-check';
import { describe, expect, it } from 'vitest';
import { change, height, niceScale, share, stepPath } from '#lib/reports/reports.ts';

/** Amounts as the API sends them */
const amount = fc.integer({ min: -100_000_000, max: 100_000_000 }).map((c) => (c / 100).toFixed(2));
const values = fc.array(fc.option(amount), { maxLength: 36 });

describe('chart maths', () => {
	it('builds an axis from zero in equal steps that covers every value', () => {
		fc.assert(
			fc.property(values, (list) => {
				const { max, ticks } = niceScale(list);
				expect(ticks[0]).toBe(0);
				expect(ticks.at(-1)).toBe(max);
				expect(ticks.length).toBeGreaterThanOrEqual(2);
				expect(ticks.length).toBeLessThanOrEqual(5);
				expect(new Set(ticks).size).toBe(ticks.length);
				for (const v of list) {
					expect(Number(v ?? 0)).toBeLessThanOrEqual(max);
					expect(height(v, max)).toBeGreaterThanOrEqual(0);
					expect(height(v, max)).toBeLessThanOrEqual(100);
				}
			})
		);
	});

	it('draws a step for exactly the months with a budget', () => {
		fc.assert(
			fc.property(values, (list) => {
				const path = stepPath(list, niceScale(list).max);
				expect(path.match(/H/g)?.length ?? 0).toBe(list.filter((v) => v !== null).length);
				expect(path).not.toContain('NaN');
			})
		);
	});

	it('never divides by zero', () => {
		fc.assert(
			fc.property(amount, amount, (current, previous) => {
				const { difference, ratio } = change(current, previous);
				expect(difference).toBeGreaterThanOrEqual(0);
				expect(ratio === null || Number.isFinite(ratio)).toBe(true);
				expect(share(current, previous)).toBeGreaterThanOrEqual(0);
				expect(share(current, previous)).toBeLessThanOrEqual(1);
			})
		);
	});
});
