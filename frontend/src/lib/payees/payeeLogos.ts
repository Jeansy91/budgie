/**
 * Own payee logos of the household: which one belongs to a transaction, and the pattern suggested
 * for a new one. A pattern is a normalized phrase (see normalize() in brands/match.ts) that has to
 * occur in the name as whole words.
 */
import { normalize, withoutCardPrefixes } from '#lib/brands/match.ts';
import { txName } from '#lib/merchants/merchants.ts';
import type { PayeeLogo, Transaction } from '#lib/types.ts';

type Named = Pick<Transaction, 'custom_name' | 'linked_merchant' | 'payee' | 'booking_text'>;

export const MIN_PATTERN = 2;
export const MAX_PATTERN = 200;

export const logoImageUrl = (logo: Pick<PayeeLogo, 'id' | 'version'>) => `/api/payee-logos/${logo.id}/image?v=${logo.version}`;

/** Whether the normalized name contains the normalized pattern as whole words */
const contains = (name: string, pattern: string) => pattern !== '' && ` ${name} `.includes(` ${pattern} `);

/** The longest matching pattern wins */
function bestFor<T extends Pick<PayeeLogo, 'pattern'>>(name: string, logos: readonly T[]): T | null {
	const normalized = normalize(name);
	let best: T | null = null;
	for (const logo of logos) {
		if (contains(normalized, logo.pattern) && (!best || logo.pattern.length > best.pattern.length)) best = logo;
	}
	return best;
}

/** Same order of names as txBrand(): the own name first, then the real merchant behind a payment service, else the payee */
export function matchLogo<T extends Pick<PayeeLogo, 'pattern'>>(tx: Named, logos: readonly T[]): T | null {
	if (!logos.length) return null;
	const own = tx.custom_name ? bestFor(tx.custom_name, logos) : null;
	return own ?? bestFor(tx.linked_merchant || tx.payee || tx.booking_text, logos);
}

const LEGAL_FORMS = [
	'gmbh',
	'mbh',
	'ggmbh',
	'ag',
	'se',
	'co',
	'kg',
	'kgaa',
	'ohg',
	'ug',
	'gbr',
	'eg',
	'ev',
	'e v',
	'inc',
	'llc',
	'ltd',
	'limited',
	'plc',
	'corp',
	'bv',
	'b v',
	'nv',
	'sa',
	's a',
	'sarl',
	's a r l',
	'cie'
].map((form) => form.split(' '));

/** Words that only join a name to its legal form */
const JOINERS = new Set(['and', 'und', 'u', 'et']);

const startsLegalForm = (words: string[], at: number) => LEGAL_FORMS.some((form) => form.every((word, i) => words[at + i] === word));

/**
 * A short pattern for a name: it ends before the first legal form or number ("Beispiel GmbH & Co. KG"
 * and "Beispiel 4711 Berlin" give "beispiel") and before the "via" that names a payment intermediary
 * ("Beispiel.com via Muster Limited" gives "beispiel com"). Leading card prefixes are left out, so that the logo
 * of a card payment also fits direct debits. The result is always a part of the normalized name, so
 * it matches that name.
 */
export function suggestPattern(name: string): string {
	const full = normalize(name);
	const words = normalize(withoutCardPrefixes(name)).split(' ');
	let start = 0;
	while (start < words.length - 1 && startsLegalForm(words, start)) start++;
	let end = start + 1;
	while (end < words.length && words[end] !== 'via' && !startsLegalForm(words, end) && !/\d/.test(words[end])) end++;
	while (end > start + 1 && JOINERS.has(words[end - 1])) end--;
	const short = words.slice(start, end).join(' ');
	const pattern = short.length >= MIN_PATTERN ? short : full;
	return pattern.slice(0, MAX_PATTERN).trim();
}

export interface PatternCheck {
	/** Long enough to be saved */
	valid: boolean;
	/** The pattern occurs in a name of this transaction */
	matches: boolean;
	/** The pattern of another, more specific logo that would still be shown for this transaction */
	shadowedBy: string | null;
}

/** Live hint of the editor: what saving a logo for `input` would mean for this transaction */
export function checkPattern(tx: Named, input: string, logos: readonly Pick<PayeeLogo, 'pattern'>[]): PatternCheck {
	const pattern = normalize(input);
	const valid = pattern.length >= MIN_PATTERN && pattern.length <= MAX_PATTERN;
	const saved = { pattern };
	const matches = valid && matchLogo(tx, [saved]) !== null;
	const winner = matches ? matchLogo(tx, [saved, ...logos.filter((l) => l.pattern !== pattern)]) : null;
	return { valid, matches, shadowedBy: winner && winner !== saved ? winner.pattern : null };
}

/** Pattern the editor starts with: the one of the current logo (saving replaces it), else a suggestion */
export function initialPattern(tx: Named, logos: readonly Pick<PayeeLogo, 'pattern'>[]): string {
	return matchLogo(tx, logos)?.pattern ?? suggestPattern(txName(tx));
}
