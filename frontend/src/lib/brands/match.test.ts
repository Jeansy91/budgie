import { describe, expect, it } from 'vitest';
import { ICONS, type BrandId } from '#lib/brands/icons.ts';
import { BRAND_RULES, brandFor, normalize, txBrand, withoutCardPrefixes } from '#lib/brands/match.ts';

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
		['Booking.com BV', 'booking'],
		['Booking Holdings', 'booking'],
		['Steampowered.com via Nuvei Limited', 'steam'],
		['Opel Bank GmbH', 'opel'],
		['Opel Automobile GmbH', 'opel'],
		['OPEL LEASING', 'opel'],
		['Opel', 'opel'],
		['Digitec Galaxus AG', 'galaxus'],
		['Galaxus Deutschland GmbH', 'galaxus'],
		['PayPal *Alza.cz', 'alza'],
		['Alza.de', 'alza'],
		['Alza', 'alza'],
		['Eneba Beispiel', 'eneba'],
		['Lieferando.de', 'justeat'],
		['TAKEAWAY.COM', 'justeat'],
		['BAUHAUS 123 BERLIN', 'bauhaus'],
		['HORNBACH BAUMARKT AG', 'hornbach'],
		['Hornbach Fil. 12', 'hornbach'],
		['toom Baumarkt GmbH', 'toom'],
		['hagebaumarkt Beispielstadt', 'hagebau'],
		['DECATHLON DEUTSCHLAND', 'decathlon'],
		['Parfuemerie Douglas', 'douglas'],
		['Douglas GmbH', 'douglas'],
		['Thalia Bücher GmbH', 'thalia'],
		['C&A Mode GmbH', 'canda'],
		['C&A 4711', 'canda'],
		['SUBWAY 12345', 'subway'],
		["Domino's Pizza", 'dominos'],
		['PIZZA HUT 7', 'pizzahut'],
		["DUNKIN' 12", 'dunkin'],
		['Shop Apotheke B.V.', 'shopapotheke'],
		['About You SE & Co. KG', 'aboutyou'],
		['GALERIA Karstadt Kaufhof', 'galeria'],
		["denn's Biomarkt", 'dennsbio'],
		['PayPal *Temu', 'temu'],
		['ING-DiBa AG', 'ing'],
		['ING 4711', 'ing'],
		['DKB AG', 'dkb'],
		['Kreditkarte DKB', 'dkb'],
		['Postbank Berlin', 'postbank'],
		['comdirect bank', 'comdirect'],
		['GLS Bank', 'glsbank'],
		['GLS Gemeinschaftsbank eG', 'glsbank'],
		['GLS Germany GmbH', 'gls'],
		['General Logistics Systems', 'gls'],
		['Deutsche Post AG', 'deutschepost'],
		['DHL Paket Deutsche Post', 'dhl'],
		['BMW Bank GmbH', 'bmw'],
		['Volkswagen Bank GmbH', 'volkswagen'],
		['UniCredit Bank GmbH HypoVereinsbank', 'unicredit'],
		['Trade Republic Bank GmbH', 'traderepublic'],
		['Techniker Krankenkasse', 'tk'],
		['Münchner Verkehrsgesellschaft mbH', 'mvg'],
		['AOK Nordwest', 'aok'],
		['AXA Versicherung AG', 'axa'],
		['E.ON Energie Deutschland GmbH', 'eon'],
		['TotalEnergies Station', 'totalenergies'],
		['STRIPE PAYMENTS UK', 'stripe'],
		['Shopify International Limited', 'shopify'],
		['SIXT GmbH & Co. KG', 'sixt'],
		['Sixt Rent a Car', 'sixt'],
		['FlixBus DE', 'flixbus'],
		['BOLT.EU', 'bolt'],
		['TIER Mobility SE', 'tier'],
		['LIME*RIDE', 'lime'],
		['Voi Technology AB', 'voi'],
		['SHARE NOW GmbH', 'sharenow'],
		['MILES Mobility GmbH', 'miles'],
		['KLM 0741234', 'klm'],
		['PayPal *Trip.com', 'tripcom'],
		['mobile.de GmbH', 'mobilede'],
		['ImmoScout24', 'immoscout24'],
		['Disney Plus', 'disneyplus'],
		['PAYPAL *DISNEY PLUS', 'disneyplus'],
		['Sky WOW', 'wow'],
		['RTL+', 'rtlplus'],
		['waipu.tv', 'waiputv'],
		['1Password', 'onepassword'],
		['Ring Protect Plan', 'ring'],
		['STRIPE *Nextcloud', 'nextcloud'],
		['Adobe Systems Software', 'adobe'],
		['Nintendo eShop', 'nintendo'],
		['ZEIT ONLINE', 'zeit'],
		['heise medien GmbH', 'heise']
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
		'VISA',
		'Douglas Meyer',
		'Thalia Schmidt',
		'Dipl. Ing. Weber',
		'Dipl Ing Weber',
		'Ing. Meyer',
		'Hornbach, Peter',
		'Sixt, Anna',
		'Post SV Musterstadt',
		'Actionteam e.V.',
		'Ring Musterstadt',
		'Ring Tankstelle',
		'Bolt, Anna',
		'Mango Thai Imbiss',
		'Miles Davis',
		'Tier Markt',
		'Dott. Rossi',
		'Bauhaus Museum',
		'C & A Schmidt',
		'Total Fitness',
		'All About You Kosmetik',
		'T-Mobile DE',
		'Heise, Anna',
		'TK Maxx',
		'Seat Meyer',
		'Wow Kebab',
		'Li Xing',
		'Audi Müller',
		'Opel, Anna',
		'Anna Opel',
		'Alza Meyer'
	])('leaves "%s" alone', (name) => {
		expect(brandFor(name)).toBeNull();
	});

	it.each<[string, BrandId]>([
		['VISA DM DROGERIE SAGT DANKE', 'dm'],
		['VISA DM Beispielstadt', 'dm'],
		['VISA ZARA BERLIN', 'zara'],
		['VISA OPEL BEISPIELSTADT', 'opel'],
		['VISA NETTO MARKEN-DISCOU', 'netto'],
		['VISA NETTO BEISPIELSTADT', 'netto'],
		['Mastercard PENNY BEISPIELSTADT', 'penny'],
		['EC-Karte ROSSMANN BEISPIEL', 'rossmann'],
		['V-PAY SATURN BEISPIELSTADT', 'saturn'],
		['VISA Debitkarte SHELL BEISPIEL', 'shell'],
		['girocard H&M HAMBURG', 'hm'],
		['Kartenzahlung C&A BEISPIELSTADT', 'canda'],
		['VISA UBER PENDING', 'uber'],
		['VISA MCDONALD BEISPIELSTADT', 'mcdonalds'],
		['MC DONALDS 123', 'mcdonalds'],
		['BURGERKING BEISPIELSTADT', 'burgerking'],
		['dm drogerie', 'dm'],
		['GOOGLE *Google One', 'google'],
		['www.bahn.de', 'deutschebahn'],
		['Telekom', 'telekom'],
		// Not relaxed to Zara: a payment service is named too
		['VISA PAYPAL ZARA KHAN MODE', 'paypal']
	])('recognizes the card payment or short form %s', (name, brand) => {
		expect(brandFor(name)).toBe(brand);
	});

	it.each([
		'DM Beispielstadt',
		'Lastschrift ZARA Khan',
		'SumUp *Penny Schmidt',
		'VISA SUMUP PENNY SCHMIDT',
		'VISA ZETTLE NIKE MEYER',
		'Karte Penny Schmidt',
		'VISA OTTO MUELLER',
		'VISA MUELLER BEISPIELSTADT',
		'VISA BOSCH BEISPIELSTADT',
		'VISA MANGO THAI',
		'VISA NETTO DEUTSCHLAND',
		'VISA GLOBUS REISEN',
		'VISA BAUHAUS MUSEUM',
		'VISA JET SKI BEISPIELSEE',
		'VISA PENNY LANE PUB',
		'VISA THALIA THEATER',
		'VISA HERMES PARIS',
		'VISA LIME BAR',
		'VISA MILES AND MORE',
		'VISA ZARATHUSTRA',
		'John McDonald',
		'VISA DEBITKARTE'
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
		if (icon.fillPath !== undefined) expect(icon.fillPath).toMatch(/^m/i);
		if (icon.viewBox !== undefined) expect(icon.viewBox).toMatch(/^0 0 \d+ \d+$/);
	});
});

describe('txBrand', () => {
	const tx = (values: Partial<Parameters<typeof txBrand>[0]>) => ({
		custom_name: null,
		linked_merchant: null,
		payee: '',
		booking_text: '',
		purpose: '',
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

	it.each<[string, string, BrandId | null]>([
		[paypal, '1000 PP.1234.PP . Zalando, Ihr Einkauf bei Zalando SE', 'zalando'],
		[paypal, 'Ihr Einkauf bei ZARA Deutschland', 'zara'],
		[paypal, 'Your purchase at Spotify AB', 'spotify'],
		['Klarna Bank AB', 'Einkauf bei MediaMarkt', 'mediamarkt'],
		['Stripe Musterladen', 'Ihr Einkauf bei Netflix', 'netflix'],
		[paypal, 'Ihr Einkauf bei Beispielladen', 'paypal'],
		[paypal, 'Ihr Einkauf bei Penny Schmidt', 'paypal'],
		[paypal, 'Ihr Einkauf bei eins zwei drei vier fuenf sechs Netflix', 'paypal'],
		[paypal, 'Danke fuer Netflix', 'paypal'],
		['', 'REWE SAGT DANKE', 'rewe'],
		['VISA', 'LIDL 4711', 'lidl'],
		['Kartenzahlung', 'ALDI SUED', 'aldiSued'],
		['VISA Debitkarte', 'Penny Schmidt', null],
		['Kartenzahlung', 'OTTO', null],
		['Anna Beispiel', 'Danke für Netflix', null],
		['Anna Beispiel', 'Ihr Einkauf bei Netflix', null],
		['REWE', 'Netflix', 'rewe']
	])('reads payee %j with purpose %j as %s', (payee, purpose, brand) => {
		expect(txBrand(tx({ payee, purpose }))).toBe(brand);
	});

	it('never reads the purpose if the real merchant is known', () => {
		expect(txBrand(tx({ linked_merchant: 'Example Bike Shop', payee: paypal, purpose: 'Ihr Einkauf bei Netflix' }))).toBeNull();
	});
});

describe('withoutCardPrefixes', () => {
	it.each([
		['VISA BÄCKEREI Beispiel', 'BÄCKEREI Beispiel'],
		['EC-Karte Müller', 'Müller'],
		['V PAY Beispiel', 'Beispiel'],
		['VISA', 'VISA'],
		['VISA DEBITKARTE', 'DEBITKARTE'],
		['Lastschrift Beispiel', 'Lastschrift Beispiel'],
		['Karte Beispiel', 'Karte Beispiel'],
		['Visavis Beispiel', 'Visavis Beispiel'],
		['', '']
	])('turns %j into %j', (name, expected) => {
		expect(withoutCardPrefixes(name)).toBe(expected);
	});
});
