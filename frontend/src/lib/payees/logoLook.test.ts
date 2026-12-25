import { describe, expect, it } from 'vitest';
import { logoLook, PLAIN } from '#lib/payees/logoLook.ts';

type Color = [number, number, number];
const ORANGE: Color = [240, 120, 20];
const BLUE: Color = [30, 60, 200];
const WHITE: Color = [255, 255, 255];
const BLACK: Color = [0, 0, 0];

/** An image drawn pixel by pixel; null is transparent */
function image(width: number, height: number, paint: (x: number, y: number) => Color | null) {
	const data = new Uint8ClampedArray(width * height * 4);
	for (let y = 0; y < height; y++) {
		for (let x = 0; x < width; x++) {
			const color = paint(x, y);
			if (color) data.set([...color, 255], (y * width + x) * 4);
		}
	}
	return logoLook(data, width, height);
}

const circle = (x: number, y: number, radius: number) => Math.hypot(x - 31.5, y - 31.5) <= radius;
/** A square with rounded corners over the whole 64 × 64 image */
const rounded = (x: number, y: number, radius: number) => {
	const dx = Math.max(radius - x - 0.5, x + 0.5 - (64 - radius), 0);
	const dy = Math.max(radius - y - 0.5, y + 0.5 - (64 - radius), 0);
	return Math.hypot(dx, dy) <= radius;
};
const orangeFill = { mode: 'fill', fit: 'cover', background: 'rgb(240, 120, 20)' };

describe('logoLook', () => {
	it('fills the tile with an opaque coloured square', () => {
		expect(image(64, 64, (x, y) => (circle(x, y, 20) ? WHITE : ORANGE))).toEqual(orangeFill);
	});

	it('takes the most frequent colour when the motif reaches the edge', () => {
		expect(image(64, 64, (x) => (x > 20 && x < 40 ? WHITE : ORANGE))).toEqual(orangeFill);
	});

	it.each([10, 15, 20])('fills the tile with an app icon with corners of radius %i', (radius) => {
		expect(image(64, 64, (x, y) => (rounded(x, y, radius) ? ORANGE : null))).toEqual(orangeFill);
	});

	it('keeps the margin of a circle on transparency', () => {
		expect(image(64, 64, (x, y) => (circle(x, y, 32) ? BLUE : null))).toEqual(PLAIN);
	});

	it('keeps the margin of a transparent logo', () => {
		expect(image(64, 64, (x, y) => (x > 10 && x < 50 && y > 20 && y < 44 ? BLACK : null))).toEqual(PLAIN);
	});

	it('keeps an opaque white background on the white tile, also with a thin dark motif', () => {
		expect(image(64, 64, (x, y) => (circle(x, y, 20) ? BLUE : WHITE))).toEqual(PLAIN);
		expect(image(64, 64, (x, y) => (x === 32 && y > 20 && y < 40 ? BLACK : WHITE))).toEqual(PLAIN);
	});

	it('puts a white logo on transparency on a dark tile', () => {
		expect(image(64, 64, (x, y) => (circle(x, y, 20) ? WHITE : null))).toEqual({ mode: 'inset', tile: 'dark' });
	});

	it('does not crop a wide banner', () => {
		expect(image(64, 20, (x, y) => (x > 10 && x < 50 && y > 5 && y < 15 ? WHITE : BLUE))).toEqual({
			mode: 'fill',
			fit: 'contain',
			background: 'rgb(30, 60, 200)'
		});
		expect(image(64, 58, () => BLUE)).toMatchObject({ fit: 'cover' });
	});

	it('leaves empty images alone', () => {
		expect(image(64, 64, () => null)).toEqual(PLAIN);
		expect(image(1, 1, () => null)).toEqual(PLAIN);
		expect(logoLook(new Uint8ClampedArray(), 0, 0)).toEqual(PLAIN);
	});
});
