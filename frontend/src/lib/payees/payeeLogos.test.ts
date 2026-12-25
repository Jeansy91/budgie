import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { normalize } from '#lib/brands/match.ts';
import { checkPattern, initialPattern, logoImageUrl, matchLogo, suggestPattern } from '#lib/payees/payeeLogos.ts';

// The same cases run in the backend (tests/test_payee_logos.py)
const cases: [string, string][] = JSON.parse(
	readFileSync(new URL('../../../../backend/tests/data/normalize_cases.json', import.meta.url), 'utf-8')
);

const tx = (payee: string, names: { custom_name?: string; linked_merchant?: string; booking_text?: string } = {}) => ({
	payee,
	custom_name: null,
	linked_merchant: null,
	booking_text: '',
	...names
});
const logos = (...patterns: string[]) => patterns.map((pattern) => ({ pattern }));

describe('normalize', () => {
	it.each(cases)('normalizes %j like the backend', (name, expected) => {
		expect(normalize(name)).toBe(expected);
	});
});

describe('matchLogo', () => {
	it('matches whole words only', () => {
		expect(matchLogo(tx('Beispiel Markt GmbH'), logos('beispiel markt'))?.pattern).toBe('beispiel markt');
		expect(matchLogo(tx('Beispielmarkt'), logos('beispiel'))).toBeNull();
		expect(matchLogo(tx('Beispiel'), logos('beispiel markt'))).toBeNull();
		expect(matchLogo(tx('Beispiel'), [])).toBeNull();
	});

	it('prefers the longest pattern', () => {
		const list = logos('beispiel', 'beispiel markt', 'markt');
		expect(matchLogo(tx('Beispiel Markt'), list)?.pattern).toBe('beispiel markt');
	});

	it('looks at the custom name first, then the merchant behind a payment service, then the payee', () => {
		const list = logos('paypal europe', 'bastelladen', 'geschenk fuer oma');
		const paid = tx('PayPal Europe', { linked_merchant: 'Bastelladen' });
		expect(matchLogo(paid, list)?.pattern).toBe('bastelladen');
		expect(matchLogo({ ...paid, custom_name: 'Geschenk für Oma' }, list)?.pattern).toBe('geschenk fuer oma');
		expect(matchLogo({ ...paid, custom_name: 'Etwas anderes' }, list)?.pattern).toBe('bastelladen');
		// An unknown real merchant does not get the logo of the payment service
		expect(matchLogo(tx('PayPal Europe', { linked_merchant: 'Unbekannt' }), list)).toBeNull();
		expect(matchLogo(tx('', { booking_text: 'Bastelladen' }), list)?.pattern).toBe('bastelladen');
	});
});

describe('suggestPattern', () => {
	it.each([
		['Beispiel Markt GmbH', 'beispiel markt'],
		['Beispiel Deutschland SE & Co. KG', 'beispiel deutschland'],
		['Muster und Co. KG', 'muster'],
		['Kegelclub Musterdorf e.V.', 'kegelclub musterdorf'],
		['Musterbank S.a.r.l. et Cie S.C.A', 'musterbank'],
		['BEISPIEL 4711 MUSTERSTADT', 'beispiel'],
		['AG Beispiel', 'beispiel'],
		['VISA BÄCKEREI BEISPIEL 4711', 'baeckerei beispiel'],
		['EC-Karte Beispiel GmbH', 'beispiel'],
		['VISA X', 'visa x'],
		['1und1 Mustertarif', '1und1 mustertarif'],
		['Steampowered.com via Nuvei Limited', 'steampowered com'],
		['Beispielshop via Muster Zahlungen', 'beispielshop'],
		['Via Beispiel', 'via beispiel'],
		['X GmbH', 'x gmbh'],
		['', '']
	])('suggests for %j: %j', (name, expected) => {
		expect(suggestPattern(name)).toBe(expected);
	});

	it('always matches the name it came from', () => {
		for (const [name] of [...cases, ['Steampowered.com via Nuvei Limited'], ['VISA & Beispiel'], ['V-PAY Mu\u0308ller']]) {
			const pattern = suggestPattern(name);
			if (pattern.length >= 2) expect(checkPattern(tx(name), pattern, []).matches, name).toBe(true);
		}
		expect(suggestPattern(`${'a'.repeat(150)} ${'b'.repeat(150)}`).length).toBeLessThanOrEqual(200);
	});
});

describe('checkPattern', () => {
	it('says whether the pattern is usable and matches', () => {
		expect(checkPattern(tx('Beispiel Markt'), 'x', [])).toEqual({ valid: false, matches: false, shadowedBy: null });
		expect(checkPattern(tx('Beispiel Markt'), 'anderes', [])).toEqual({ valid: true, matches: false, shadowedBy: null });
		expect(checkPattern(tx('Beispiel Markt'), 'Beispiel!', [])).toEqual({ valid: true, matches: true, shadowedBy: null });
	});

	it('warns when a more specific logo would still win', () => {
		const list = logos('beispiel markt');
		expect(checkPattern(tx('Beispiel Markt'), 'beispiel', list).shadowedBy).toBe('beispiel markt');
		expect(checkPattern(tx('Beispiel Markt'), 'beispiel markt', list).shadowedBy).toBeNull();
	});
});

describe('editor helpers', () => {
	it('starts with the pattern of the current logo, else with a suggestion for the shown name', () => {
		expect(initialPattern(tx('Beispiel Markt GmbH'), logos('markt'))).toBe('markt');
		expect(initialPattern(tx('PayPal Europe', { linked_merchant: 'Bastelladen GmbH' }), [])).toBe('bastelladen');
	});

	it('builds a versioned image URL', () => {
		expect(logoImageUrl({ id: 3, version: '17' })).toBe('/api/payee-logos/3/image?v=17');
	});
});
