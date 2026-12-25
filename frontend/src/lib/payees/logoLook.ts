/**
 * Decides from the pixels of an own logo how its tile shows it, so that an app icon with its own
 * background fills the tile like a bundled logo and everything else keeps a margin.
 */

export type LogoLook =
	/** The image covers the tile; `background` shows where it is transparent or not square */
	| { mode: 'fill'; fit: 'cover' | 'contain'; background: string }
	/** The whole image with a margin, on a white tile or on a dark one for white logos */
	| { mode: 'inset'; tile: 'light' | 'dark' };

export const PLAIN: LogoLook = { mode: 'inset', tile: 'light' };

/** Alpha from which a pixel of the edge counts as opaque */
const OPAQUE = 240;
/** Alpha up to which a pixel counts as invisible */
const INVISIBLE = 16;
/** Smallest channel of a colour that is (nearly) white */
const WHITE = 235;
/** Share of the edge that has to be opaque for the image to fill the tile */
const EDGE_SHARE = 0.6;
/** Share of the visible pixels that has to be white for a dark tile */
const WHITE_SHARE = 0.95;
/** Longer side divided by shorter side up to which cropping the image is harmless */
const SQUARE_RATIO = 1.15;

type Rgb = [number, number, number];

const isWhite = (rgb: Rgb) => Math.min(...rgb) >= WHITE;

/**
 * The pixels along the edge, one line inside the outermost one, which is often anti-aliased. A line
 * inside also still finds most of the edge of an app icon with rounded corners.
 */
function edgePixels(data: Uint8ClampedArray, width: number, height: number): number[] {
	const inset = Math.min(width, height) >= 16 ? 1 : 0;
	const right = width - 1 - inset;
	const bottom = height - 1 - inset;
	const offsets: number[] = [];
	for (let x = inset; x <= right; x++) offsets.push((inset * width + x) * 4, (bottom * width + x) * 4);
	for (let y = inset + 1; y < bottom; y++) offsets.push((y * width + inset) * 4, (y * width + right) * 4);
	return offsets.filter((at) => at < data.length);
}

/** The most frequent colour: the mean of the largest group of similar pixels */
function dominantColor(data: Uint8ClampedArray, offsets: number[]): Rgb {
	const groups = new Map<number, { count: number; sum: Rgb }>();
	let largest = { count: 0, sum: [0, 0, 0] as Rgb };
	for (const at of offsets) {
		const key = ((data[at] >> 4) << 8) | ((data[at + 1] >> 4) << 4) | (data[at + 2] >> 4);
		const group = groups.get(key) ?? { count: 0, sum: [0, 0, 0] as Rgb };
		groups.set(key, group);
		group.count++;
		for (let c = 0; c < 3; c++) group.sum[c] += data[at + c];
		if (group.count > largest.count) largest = group;
	}
	return largest.sum.map((sum) => Math.round(sum / largest.count)) as Rgb;
}

/** Whether nearly everything visible is white, weighted by opacity */
function mostlyWhite(data: Uint8ClampedArray): boolean {
	let visible = 0;
	let white = 0;
	for (let at = 0; at < data.length; at += 4) {
		const alpha = data[at + 3];
		if (alpha <= INVISIBLE) continue;
		visible += alpha;
		if (isWhite([data[at], data[at + 1], data[at + 2]])) white += alpha;
	}
	return visible > 0 && white >= WHITE_SHARE * visible;
}

/** `data` holds width × height RGBA pixels, as ImageData does */
export function logoLook(data: Uint8ClampedArray, width: number, height: number): LogoLook {
	if (width < 1 || height < 1) return PLAIN;
	const edge = edgePixels(data, width, height);
	const opaque = edge.filter((at) => data[at + 3] >= OPAQUE);
	if (opaque.length >= EDGE_SHARE * edge.length) {
		const color = dominantColor(data, opaque);
		if (isWhite(color)) return PLAIN;
		const fit = Math.max(width, height) / Math.min(width, height) > SQUARE_RATIO ? 'contain' : 'cover';
		return { mode: 'fill', fit, background: `rgb(${color.join(', ')})` };
	}
	return mostlyWhite(data) ? { mode: 'inset', tile: 'dark' } : PLAIN;
}
