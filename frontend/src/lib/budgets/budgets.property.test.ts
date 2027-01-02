import * as fc from 'fast-check';
import { describe, expect, it } from 'vitest';
import { progress } from '#lib/budgets/budgets.ts';

const cents = fc.integer({ min: -1_000_000_000, max: 1_000_000_000 });
const asAmount = (value: number) => (value / 100).toFixed(2);

describe('progress properties', () => {
	it('keeps the bar within bounds and agrees with the sign of what is left', () => {
		fc.assert(
			fc.property(cents, cents, (spent, amount) => {
				const p = progress(asAmount(spent), asAmount(amount));
				expect(p.pct).toBeGreaterThanOrEqual(0);
				expect(p.pct).toBeLessThanOrEqual(100);
				expect(p.over).toBe(spent > amount);
				expect(Math.round(p.left * 100)).toBe(amount - spent);
				if (p.over && amount <= 0) expect(p.pct).toBe(100);
			})
		);
	});
});
