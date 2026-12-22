import { describe, expect, it } from 'vitest';
import { ICONS, type BrandId } from './icons';
import { BRAND_RULES, brandFor, normalize, txBrand } from './match';

describe('normalize', () => {
	it('spells out umlauts, "&" and "+" and drops punctuation and diacritics', () => {
		expect(normalize('  MÜLLER-Straße  Café ')).toBe('mueller strasse cafe');
		expect(normalize('Mu\u0308ller')).toBe('mueller');
		expect(normalize('H&M 1&1 Paramount+')).toBe('h and m 1 and 1 paramount plus');
		expect(normalize("McDonald's")).toBe('mcdonald s');
		expect(normalize('***')).toBe('');
	});
});

describe('brandFor', () => {
	const cases: [string, BrandId][] = [
		['REWE Markt GmbH', 'rewe'],
		['REWE SAGT DANKE. 4711', 'rewe'],
		['EDEKA Center Beispielstadt', 'edeka'],
		['LIDL DIENSTLEISTUNG', 'lidl'],
		['ALDI SUED SAGT DANKE', 'aldiSued'],
		['ALDI SÜD', 'aldiSued'],
		['ALDI Nord 0815', 'aldiNord'],
		['PENNY SAGT DANKE', 'penny'],
		['Penny Markt', 'penny'],
		['NETTO MARKEN-DISCOUNT', 'netto'],
		['NETTO', 'netto'],
		['dm-drogerie markt', 'dm'],
		['DM FIL.1234', 'dm'],
		['Dirk Rossmann GmbH', 'rossmann'],
		['ROSSMANN 1234', 'rossmann'],
		['Müller Handels GmbH', 'mueller'],
		['Mueller Holding', 'mueller'],
		['Drogerie Müller', 'mueller'],
		['MUELLER SAGT DANKE', 'mueller'],
		['Media Markt Beispielstadt', 'mediamarkt'],
		['OTTO', 'otto'],
		['OTTO GmbH & Co KG', 'otto'],
		['otto.de', 'otto'],
		['PAYPAL *OTTO', 'otto'],
		['VISA ZARA 0123 BERLIN', 'zara'],
		['H&M Online', 'hm'],
		['H & M Hennes & Mauritz', 'hm'],
		['Shell 1234', 'shell'],
		['ARAL Station 99', 'aral'],
		['JET Tankstelle', 'jet'],
		['McDonalds 123', 'mcdonalds'],
		["McDonald's", 'mcdonalds'],
		['UBER   *EATS', 'ubereats'],
		['Uber BV', 'uber'],
		['AMZN Mktp DE', 'amazon'],
		['Amazon Prime*AB12', 'amazon'],
		['AMAZON PAYMENTS EUROPE S.C.A.', 'amazon'],
		['Audible GmbH', 'audible'],
		['APPLE.COM/BILL', 'apple'],
		['Google Ireland Limited', 'google'],
		['GOOGLE *Google Play Ap', 'googleplay'],
		['GOOGLE *YouTube', 'youtube'],
		['PAYPAL *SPOTIFY', 'spotify'],
		['PayPal *Steam Games', 'steam'],
		['Steam via PayPal', 'steam'],
		['Klarna*Zalando', 'zalando'],
		['Klarna Bank AB', 'klarna'],
		['PayPal Europe S.a.r.l. et Cie S.C.A', 'paypal'],
		['DB Vertrieb GmbH', 'deutschebahn'],
		['Telekom Deutschland GmbH', 'telekom'],
		['Telefonica Germany GmbH + Co. OHG', 'o2'],
		['1&1 Telecom GmbH', 'einsundeins'],
		['Paramount+', 'paramountplus'],
		['eBay Kleinanzeigen', 'kleinanzeigen'],
		['Kreissparkasse Beispielstadt', 'sparkasse'],
		['Microsoft*Xbox', 'xbox'],
		['Microsoft Ireland', 'microsoft'],
		['OPENAI *CHATGPT SUBSCR', 'openai'],
		['ANTHROPIC', 'claude'],
		['Sony Interactive Entertainment', 'playstation'],
		['Booking.com BV', 'booking']
	];

	it.each(cases)('recognizes %s', (name, brand) => {
		expect(brandFor(name)).toBe(brand);
	});

	it.each([
		'',
		'***',
		'Bäckerei Beispiel',
		'rewerb',
		'Shellfish Bar',
		'Appleton',
		'Bausparkasse Beispiel',
		'ALDI',
		'Otto Müller',
		'Anna Otto',
		'Otto de Vries',
		'Penny Schmidt',
		'Nike Meyer',
		'Claude Dupont',
		'Zara Khan',
		'Müller, Anna',
		'Müller',
		'Müller GmbH',
		'H. und M. Schmidt',
		'H & M Schmidt',
		'Globus Reisen',
		'Netto ApS & Co. KG',
		'NETTO Deutschland',
		'SumUp *Penny Schmidt',
		'VISA'
	])('leaves "%s" alone', (name) => {
		expect(brandFor(name)).toBeNull();
	});

	it('has exactly one rule per icon', () => {
		expect(Object.keys(BRAND_RULES).sort()).toEqual(Object.keys(ICONS).sort());
	});

	it('writes all rules in the normalized form', () => {
		for (const rule of Object.values(BRAND_RULES)) {
			for (const phrase of [...(rule.phrases ?? []), ...(rule.strict ?? []), ...(rule.except ?? [])]) {
				expect(normalize(phrase)).toBe(phrase);
			}
		}
	});
});

describe('icons', () => {
	it.each(Object.entries(ICONS))('%s has a colour, a title and a path', (_id, icon) => {
		expect(icon.color).toMatch(/^#[0-9A-F]{6}$/i);
		expect(icon.title).not.toBe('');
		expect(icon.path).toMatch(/^m/i);
		if (icon.viewBox !== undefined) expect(icon.viewBox).toMatch(/^0 0 \d+ \d+$/);
	});
});

describe('txBrand', () => {
	const tx = (values: Partial<Parameters<typeof txBrand>[0]>) => ({
		custom_name: null,
		linked_merchant: null,
		payee: '',
		booking_text: '',
		...values
	});
	const paypal = 'PayPal Europe S.a.r.l.';

	it('prefers a brand in the own name', () => {
		expect(txBrand(tx({ custom_name: 'Netflix', linked_merchant: 'Spotify', payee: paypal }))).toBe('netflix');
	});

	it('ignores an own name without a brand', () => {
		expect(txBrand(tx({ custom_name: 'Groceries', payee: 'REWE Markt GmbH' }))).toBe('rewe');
	});

	it('uses only the real merchant if there is one', () => {
		expect(txBrand(tx({ linked_merchant: 'Spotify', payee: paypal }))).toBe('spotify');
		expect(txBrand(tx({ linked_merchant: 'Example Bike Shop', payee: paypal }))).toBeNull();
	});

	it('falls back from the payee to the booking text', () => {
		expect(txBrand(tx({ payee: paypal }))).toBe('paypal');
		expect(txBrand(tx({ booking_text: 'LIDL' }))).toBe('lidl');
		expect(txBrand(tx({ payee: 'Example Payee', booking_text: 'LIDL' }))).toBeNull();
	});
});
