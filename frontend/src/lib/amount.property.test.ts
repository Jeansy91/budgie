import * as fc from 'fast-check';
import { describe, expect, it } from 'vitest';
import { parseAmount } from '#lib/amount.ts';

const cents = fc.integer({ min: 1, max: 999_999_999_999 });

describe('parseAmount (properties)', () => {
	it('reads every amount in German and English notation, grouped or not', () => {
		fc.assert(
			fc.property(cents, fc.constantFrom('de', 'en'), fc.boolean(), (value, locale, grouped) => {
				const whole = String(Math.floor(value / 100));
				const rest = String(value % 100).padStart(2, '0');
				const [group, decimal] = locale === 'de' ? ['.', ','] : [',', '.'];
				const integer = grouped ? whole.replace(/\B(?=(\d{3})+$)/g, group) : whole;
				expect(parseAmount(`${integer}${decimal}${rest}`)).toBe(`${whole}.${rest}`);
			})
		);
	});

	it('returns null or a positive amount with two decimals that parses to itself', () => {
		const text = fc.oneof(fc.string(), fc.string({ unit: fc.constantFrom(...'0123456789.,- ') }));
		fc.assert(
			fc.property(text, (input) => {
				const out = parseAmount(input);
				if (out === null) return;
				expect(out).toMatch(/^(0|[1-9]\d{0,9})\.\d{2}$/);
				expect(Number(out)).toBeGreaterThan(0);
				expect(parseAmount(out)).toBe(out);
			})
		);
	});
});
