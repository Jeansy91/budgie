import { describe, expect, it } from 'vitest';
import { NONE_COLOR, PALETTE, avatarColor, colorFor, initials, onColor, categoryColors } from '#lib/colors.ts';

describe('colorFor', () => {
	it('returns the neutral color for missing or negative indexes', () => {
		expect(colorFor(undefined)).toBe(NONE_COLOR);
		expect(colorFor(-1)).toBe(NONE_COLOR);
	});

	it('picks palette entries and wraps around', () => {
		expect(colorFor(0)).toBe(PALETTE[0]);
		expect(colorFor(PALETTE.length)).toBe(PALETTE[0]);
		expect(colorFor(PALETTE.length + 2)).toBe(PALETTE[2]);
	});
});

describe('avatarColor', () => {
	it('is deterministic and always a palette color', () => {
		expect(avatarColor('REWE Markt')).toBe(avatarColor('REWE Markt'));
		for (const name of ['', 'a', 'Müller & Söhne', 'x'.repeat(500)]) {
			expect(PALETTE).toContain(avatarColor(name));
		}
	});
});

describe('initials', () => {
	it('uses the first letters of the first two words, upper-cased', () => {
		expect(initials('rewe markt gmbh')).toBe('RM');
		expect(initials('Amazon')).toBe('A');
	});

	it('ignores punctuation and handles unicode letters', () => {
		expect(initials('  --Äpfel & Birnen--')).toBe('ÄB');
	});

	it('falls back to a question mark', () => {
		expect(initials('')).toBe('?');
		expect(initials('***')).toBe('?');
	});
});

describe('onColor', () => {
	it('puts a white glyph on dark colours and a near-black one on light colours', () => {
		for (const dark of ['#000000', '#00005F', '#0050AA', '#CC071E', '#FF0000']) expect(onColor(dark)).toBe('#ffffff');
		for (const light of ['#ffffff', '#FFE500', '#F8F8F5', '#FFB3C7']) expect(onColor(light)).toBe('#111111');
	});

	it('accepts lower and upper case', () => {
		expect(onColor('#ffe500')).toBe(onColor('#FFE500'));
	});
});

describe('categoryColors', () => {
	it('gives subcategories the color of their main category', () => {
		const colors = categoryColors([
			{ id: 1, children: [{ id: 2 }] },
			{ id: 3, children: [] }
		]);
		expect(colors.get(1)).toBe(colorFor(0));
		expect(colors.get(2)).toBe(colorFor(0));
		expect(colors.get(3)).toBe(colorFor(1));
	});
});
