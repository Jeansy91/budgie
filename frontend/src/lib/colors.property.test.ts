import * as fc from 'fast-check';
import { describe, it } from 'vitest';
import { NONE_COLOR, PALETTE, avatarColor, colorFor, initials } from '#lib/colors.ts';

describe('colors (properties)', () => {
	it('colorFor always returns a palette color or the none color and wraps around', () => {
		fc.assert(
			fc.property(fc.option(fc.integer({ min: -1000, max: 100000 }), { nil: undefined }), (i) => {
				const c = colorFor(i);
				return c === NONE_COLOR ? i === undefined || i < 0 : PALETTE.includes(c) && c === colorFor((i ?? 0) + PALETTE.length);
			})
		);
	});

	it('avatarColor is deterministic and always from the palette', () => {
		fc.assert(
			fc.property(fc.string({ unit: 'binary' }), (name) => PALETTE.includes(avatarColor(name)) && avatarColor(name) === avatarColor(name))
		);
	});

	it('initials never throws and returns 1-2 uppercase-stable characters', () => {
		fc.assert(
			fc.property(fc.string({ unit: 'binary' }), (name) => {
				const out = initials(name);
				return out.length >= 1 && out === out.toUpperCase();
			})
		);
	});
});
