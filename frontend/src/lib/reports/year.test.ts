import { describe, expect, it } from 'vitest';
import { NONE_COLOR, PALETTE } from '#lib/colors.ts';
import { change, changeSentence } from '#lib/reports/reports.ts';
import { heat, historyMonth, MAX_HEAT, wholeEuros } from '#lib/reports/year.ts';

it('heat is relative to the largest amount of the row', () => {
	const row = ['100.00', '50.00', '0.00', '-20.00', null];
	expect(row.map((a) => heat(a, row))).toEqual([MAX_HEAT, MAX_HEAT / 2, 0, 0, 0]);
	expect(heat('-5', ['-5', null])).toBe(0);
});

describe('contrast on tinted cells', () => {
	const rgb = (hex: string) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
	const luminance = (color: number[]) => {
		const [r, g, b] = color.map((v) => {
			const c = v / 255;
			return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
		});
		return 0.2126 * r + 0.7152 * g + 0.0722 * b;
	};
	const contrast = (a: number[], b: number[]) => {
		const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x);
		return (light + 0.05) / (dark + 0.05);
	};

	// --text on --surface of app.css
	it.each([
		['light', '#0f172a', '#ffffff'],
		['dark', '#e6ebf5', '#111a2e']
	])('is at least 4.5:1 in %s mode', (_, text, surface) => {
		for (const color of [...PALETTE, NONE_COLOR]) {
			const mixed = rgb(color).map((v, i) => (v * MAX_HEAT + rgb(surface)[i] * (100 - MAX_HEAT)) / 100);
			expect(contrast(rgb(text), mixed), color).toBeGreaterThanOrEqual(4.5);
		}
	});
});

it('wholeEuros rounds and has no negative zero', () => {
	expect(wholeEuros('1234.50')).toMatch(/^1.235$/);
	expect(wholeEuros('-0.30')).toBe('0');
	expect(wholeEuros('-8.00')).toMatch(/^.8$/);
});

it('historyMonth ends with the shown year', () => {
	expect(historyMonth(2025, '2026-11', '2025-03')).toBe('2025-12');
	expect(historyMonth(2026, '2026-11', '2026-03')).toBe('2026-11');
	expect(historyMonth(2027, '2026-11', '2027-03')).toBe('2027-03');
});

it('changeSentence leaves out the percentage of nothing', () => {
	expect(changeSentence(change('112', '100'))).toMatch(/12.*%/);
	expect(changeSentence(change('10', '0'))).not.toContain('%');
	expect(changeSentence(change('5', '5'))).not.toContain('%');
});
