import * as fc from 'fast-check';
import { describe, it } from 'vitest';
import { ICONS } from '#lib/brands/icons.ts';
import { BRAND_RULES, brandFor } from '#lib/brands/match.ts';

const words = Object.values(BRAND_RULES).flatMap((rule) => [...(rule.phrases ?? []), ...(rule.strict ?? [])]);

describe('brandFor (properties)', () => {
	it('never throws and returns null or a known brand', () => {
		const name = fc.oneof(
			fc.string({ unit: 'binary', maxLength: 500 }),
			fc.array(fc.oneof(fc.constantFrom(...words, 'paypal', 'gmbh', '*', '&', '+'), fc.string({ unit: 'binary' }))).map((w) => w.join(' '))
		);
		fc.assert(
			fc.property(name, (value) => {
				const brand = brandFor(value);
				return brand === null || brand in ICONS;
			})
		);
	});
});
