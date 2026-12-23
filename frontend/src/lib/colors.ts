/** Fixed color palette for main categories (by position in the category tree). */
export const PALETTE = [
	'#10b981',
	'#6366f1',
	'#f59e0b',
	'#ec4899',
	'#0ea5e9',
	'#8b5cf6',
	'#ef4444',
	'#14b8a6',
	'#f97316',
	'#84cc16',
	'#06b6d4',
	'#a855f7',
	'#64748b',
	'#eab308'
];
export const NONE_COLOR = '#94a3b8';

export function colorFor(index: number | undefined): string {
	return index === undefined || index < 0 ? NONE_COLOR : PALETTE[index % PALETTE.length];
}

/** Color per category ID: subcategories have the color of their main category. */
export function categoryColors(categories: { id: number; children: { id: number }[] }[]): Map<number, string> {
	const colors = new Map<number, string>();
	categories.forEach((main, i) => {
		for (const c of [main, ...main.children]) colors.set(c.id, colorFor(i));
	});
	return colors;
}

/** Color for a payee avatar, derived deterministically from the name. */
export function avatarColor(name: string): string {
	let h = 0;
	for (const ch of name) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
	return PALETTE[h % PALETTE.length];
}

export function initials(name: string): string {
	const words = name
		.replace(/[^\p{L}\p{N} ]/gu, ' ')
		.split(/\s+/)
		.filter(Boolean);
	return ((words[0]?.[0] ?? '?') + (words[1]?.[0] ?? '')).toUpperCase();
}

/** WCAG relative luminance of a #RRGGBB colour, from 0 (black) to 1 (white). */
function luminance(hex: string): number {
	const [r, g, b] = [1, 3, 5].map((i) => {
		const c = parseInt(hex.slice(i, i + 2), 16) / 255;
		return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
	});
	return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

const DARK_GLYPH = '#111111';

/** Minimum contrast of graphics in WCAG 2.1 (1.4.11) */
const MIN_GRAPHIC_CONTRAST = 3;

/** White as long as it is legible on the #RRGGBB background (most brands use it), otherwise near-black. */
export function onColor(hex: string): '#ffffff' | typeof DARK_GLYPH {
	return 1.05 / (luminance(hex) + 0.05) >= MIN_GRAPHIC_CONTRAST ? '#ffffff' : DARK_GLYPH;
}
