/**
 * Recognizes well-known companies in payee names, to show their logo.
 *
 * Names are normalized and compared as whole words, never as substrings. A brand has
 * - `phrases`: distinctive enough to match anywhere in a name, and/or
 * - `strict` names: also ordinary words, first names or surnames ("Otto", "Penny"). They only count
 *   at the start of the name (behind card or payment prefixes), either as the complete name or
 *   followed by a legal form, a business word or a number.
 *
 * If several brands occur in one name, the lowest tier wins:
 * 0. products that would otherwise be taken for their parent (Uber Eats, Google Play)
 * 1. merchants and everything else
 * 2. companies that also bill or sell for others (Amazon, Google, Apple, Microsoft, Uber)
 * 3. payment services (PayPal, Klarna), so that "PAYPAL *SPOTIFY" is Spotify
 * Within a tier the brand named first wins, then the longer match.
 */
import type { Transaction } from '../types';
import type { BrandId } from './icons';

export interface BrandRule {
	phrases?: string[];
	strict?: string[];
	/** Default 1 */
	tier?: 0 | 1 | 2 | 3;
	/** Names containing one of these belong to another company */
	except?: string[];
}

/** All phrases and names are written in the normalized form, see normalize() */
export const BRAND_RULES: Record<BrandId, BrandRule> = {
	rewe: { phrases: ['rewe'] },
	edeka: { phrases: ['edeka'] },
	lidl: { phrases: ['lidl'] },
	aldiNord: { phrases: ['aldi nord'] },
	aldiSued: { phrases: ['aldi sued', 'aldi sud'] },
	kaufland: { phrases: ['kaufland'] },
	penny: { strict: ['penny'] },
	// "Netto ApS" (also trading as "Netto Deutschland") is a different company with another logo
	netto: { phrases: ['netto marken discount'], strict: ['netto'], except: ['netto aps', 'netto deutschland'] },
	globus: { phrases: ['globus baumarkt', 'globus handelshof'], strict: ['globus'] },
	dm: { phrases: ['dm drogerie markt', 'dm drogeriemarkt'], strict: ['dm'] },
	rossmann: { phrases: ['dirk rossmann', 'rossmann drogerie'], strict: ['rossmann'] },
	// A common surname: only names that clearly mean the drugstore
	mueller: {
		phrases: ['mueller handels', 'mueller holding', 'drogerie mueller', 'mueller drogerie', 'mueller drogeriemarkt', 'mueller sagt danke']
	},
	ikea: { phrases: ['ikea'] },
	mediamarkt: { phrases: ['media markt', 'mediamarkt'] },
	saturn: { phrases: ['saturn electro'], strict: ['saturn'] },
	zalando: { phrases: ['zalando'] },
	otto: { strict: ['otto'] },
	ebay: { phrases: ['ebay'] },
	kleinanzeigen: { phrases: ['ebay kleinanzeigen'], strict: ['kleinanzeigen'] },
	vinted: { phrases: ['vinted'] },
	etsy: { phrases: ['etsy'] },
	aliexpress: { phrases: ['aliexpress', 'ali express'] },
	hm: { phrases: ['hennes and mauritz'], strict: ['h and m'] },
	zara: { strict: ['zara'] },
	uniqlo: { phrases: ['uniqlo'] },
	nike: { strict: ['nike'] },
	adidas: { phrases: ['adidas'] },
	puma: { strict: ['puma'] },
	hellofresh: { phrases: ['hellofresh', 'hello fresh'] },
	mcdonalds: { phrases: ['mcdonalds', 'mcdonald s'] },
	burgerking: { phrases: ['burger king'] },
	kfc: { phrases: ['kfc'] },
	starbucks: { phrases: ['starbucks'] },
	ubereats: { phrases: ['uber eats', 'ubereats'], tier: 0 },
	justeat: { phrases: ['just eat'] },
	paypal: { phrases: ['paypal'], tier: 3 },
	klarna: { phrases: ['klarna'], tier: 3 },
	n26: { phrases: ['n26'] },
	revolut: { phrases: ['revolut'] },
	wise: { phrases: ['transferwise'], strict: ['wise'] },
	commerzbank: { phrases: ['commerzbank'] },
	deutschebank: { phrases: ['deutsche bank'] },
	sparkasse: { phrases: ['sparkasse', 'kreissparkasse', 'stadtsparkasse'] },
	westernunion: { phrases: ['western union'] },
	payback: { strict: ['payback'] },
	netflix: { phrases: ['netflix'] },
	spotify: { phrases: ['spotify'] },
	dazn: { phrases: ['dazn'] },
	sky: { strict: ['sky'] },
	audible: { phrases: ['audible'] },
	youtube: { phrases: ['youtube'] },
	twitch: { phrases: ['twitch'] },
	crunchyroll: { phrases: ['crunchyroll'] },
	deezer: { phrases: ['deezer'] },
	soundcloud: { phrases: ['soundcloud'] },
	paramountplus: { phrases: ['paramount plus'] },
	apple: { phrases: ['apple com bill', 'itunes'], strict: ['apple'], tier: 2 },
	google: { phrases: ['google payment', 'google ireland', 'google cloud'], strict: ['google'], tier: 2 },
	googleplay: { phrases: ['google play'], tier: 0 },
	dropbox: { phrases: ['dropbox'] },
	github: { phrases: ['github'] },
	claude: { phrases: ['anthropic', 'claude ai'], strict: ['claude'] },
	perplexity: { phrases: ['perplexity'] },
	duolingo: { phrases: ['duolingo'] },
	notion: { phrases: ['notion labs'], strict: ['notion'] },
	discord: { strict: ['discord'] },
	jetbrains: { phrases: ['jetbrains'] },
	figma: { phrases: ['figma'] },
	cloudflare: { phrases: ['cloudflare'] },
	hetzner: { strict: ['hetzner'] },
	ionos: { phrases: ['ionos'] },
	ovh: { phrases: ['ovh', 'ovhcloud'] },
	digitalocean: { phrases: ['digitalocean', 'digital ocean'] },
	namecheap: { phrases: ['namecheap'] },
	godaddy: { phrases: ['godaddy'] },
	nordvpn: { phrases: ['nordvpn'] },
	expressvpn: { phrases: ['expressvpn'] },
	mullvad: { phrases: ['mullvad'] },
	proton: { phrases: ['protonmail', 'protonvpn', 'proton vpn', 'proton mail'], strict: ['proton'] },
	bitwarden: { phrases: ['bitwarden'] },
	patreon: { phrases: ['patreon'] },
	kofi: { phrases: ['ko fi'] },
	kickstarter: { phrases: ['kickstarter'] },
	steam: { phrases: ['steamgames', 'steam games', 'steam purchase', 'valve'], strict: ['steam'] },
	playstation: { phrases: ['playstation', 'sony interactive'] },
	epicgames: { phrases: ['epic games'] },
	ea: { phrases: ['electronic arts', 'ea swiss'], strict: ['ea'] },
	ubisoft: { phrases: ['ubisoft'] },
	riotgames: { phrases: ['riot games'] },
	rockstargames: { phrases: ['rockstar games'] },
	telekom: { phrases: ['telekom deutschland', 'deutsche telekom'] },
	vodafone: { phrases: ['vodafone'] },
	o2: { phrases: ['o2', 'telefonica germany'] },
	einsundeins: { phrases: ['1 and 1', '1 und 1', '1und1'] },
	deutschebahn: { phrases: ['deutsche bahn', 'db vertrieb', 'db fernverkehr', 'db regio'] },
	bvg: { phrases: ['bvg'] },
	nextbike: { phrases: ['nextbike'] },
	uber: { phrases: ['uber trip'], strict: ['uber'], tier: 2 },
	shell: { phrases: ['shell recharge'], strict: ['shell'] },
	aral: { strict: ['aral'] },
	jet: { strict: ['jet'] },
	tesla: { strict: ['tesla'] },
	lufthansa: { phrases: ['lufthansa'] },
	ryanair: { phrases: ['ryanair'] },
	wizzair: { phrases: ['wizz air', 'wizzair'] },
	tui: { strict: ['tui'] },
	airbnb: { phrases: ['airbnb'] },
	booking: { phrases: ['booking com'] },
	expedia: { phrases: ['expedia'] },
	hotelscom: { phrases: ['hotels com'] },
	tripadvisor: { phrases: ['tripadvisor'] },
	hilton: { phrases: ['hilton hotel', 'hilton garden inn'], strict: ['hilton'] },
	marriott: { phrases: ['marriott hotel'], strict: ['marriott'] },
	dhl: { phrases: ['dhl'] },
	dpd: { phrases: ['dpd'] },
	hermes: { phrases: ['hermes paketshop'], strict: ['hermes'] },
	ups: { strict: ['ups'] },
	fedex: { phrases: ['fedex'] },
	samsung: { phrases: ['samsung'] },
	bosch: { phrases: ['robert bosch'], strict: ['bosch'] },
	siemens: { strict: ['siemens'] },
	garmin: { strict: ['garmin'] },
	strava: { phrases: ['strava'] },
	komoot: { phrases: ['komoot'] },
	peloton: { strict: ['peloton'] },
	fitbit: { phrases: ['fitbit'] },
	amazon: { phrases: ['amazon', 'amzn', 'prime video'], tier: 2 },
	microsoft: { phrases: ['microsoft', 'msft'], tier: 2 },
	xbox: { phrases: ['xbox'] },
	openai: { phrases: ['openai', 'chatgpt'] }
};

/** Leading words that say how something was paid, ignored in front of a strict name */
const PREFIXES = new Set(
	'visa mastercard maestro girocard ec debit kartenzahlung kartenumsatz lastschrift paypal pp klarna sumup zettle sp www'.split(' ')
);

/** Words after a strict name that show it is a company and not a person */
const QUALIFIERS = new Set(
	'gmbh mbh ag se kg kgaa co inc llc ltd limited plc bv sarl sagt danke markt filiale fil store shop online deutschland germany europe international payments handels holding tankstelle station via'.split(
		' '
	)
);
/** Also parts of personal names ("de Vries"), so they only qualify as the end of a domain name */
const DOMAIN_ENDINGS = new Set(['de', 'com', 'eu']);

const UMLAUTS: Record<string, string> = { ä: 'ae', ö: 'oe', ü: 'ue', ß: 'ss' };

/** Lower case words separated by single spaces; "&" reads "and" and "+" reads "plus" */
export function normalize(name: string): string {
	return name
		.normalize('NFC')
		.toLowerCase()
		.replace(/[äöüß]/g, (c) => UMLAUTS[c])
		.normalize('NFD')
		.replace(/\p{M}/gu, '')
		.replace(/&/g, ' and ')
		.replace(/\+/g, ' plus ')
		.replace(/[^a-z0-9]+/g, ' ')
		.trim();
}

/** The words without leading payment prefixes; the last word is always kept */
function withoutPrefixes(words: string[]): string[] {
	let start = 0;
	while (start < words.length - 1 && PREFIXES.has(words[start])) start++;
	return words.slice(start);
}

function isStrictMatch(words: string[], strictName: string): boolean {
	const length = strictName.split(' ').length;
	if (words.slice(0, length).join(' ') !== strictName) return false;
	const next = words[length];
	if (next === undefined || QUALIFIERS.has(next) || /\d/.test(next)) return true;
	return DOMAIN_ENDINGS.has(next) && words.length === length + 1;
}

export function brandFor(name: string): BrandId | null {
	const words = normalize(name).split(' ');
	const text = ` ${words.join(' ')} `;
	const stripped = withoutPrefixes(words);
	// Where the stripped name starts inside `text`, to compare positions of strict names and phrases
	const offset = words.slice(0, words.length - stripped.length).join(' ').length;

	let best: { id: BrandId; tier: number; at: number; length: number } | null = null;
	for (const [id, rule] of Object.entries(BRAND_RULES) as [BrandId, BrandRule][]) {
		if (rule.except?.some((phrase) => text.includes(` ${phrase} `))) continue;
		const tier = rule.tier ?? 1;
		const consider = (at: number, length: number) => {
			if (!best || tier < best.tier || (tier === best.tier && (at < best.at || (at === best.at && length > best.length))))
				best = { id, tier, at, length };
		};
		for (const phrase of rule.phrases ?? []) {
			const at = text.indexOf(` ${phrase} `);
			if (at >= 0) consider(at, phrase.length);
		}
		for (const strictName of rule.strict ?? []) {
			if (isStrictMatch(stripped, strictName)) consider(offset, strictName.length);
		}
	}
	// TypeScript does not follow the assignments inside consider()
	return (best as { id: BrandId } | null)?.id ?? null;
}

/**
 * Logo of a transaction: the own name if it is a brand, otherwise the real merchant behind a payment
 * service, otherwise the payee. An unknown real merchant gets no logo rather than the one of PayPal.
 */
export function txBrand(tx: Pick<Transaction, 'custom_name' | 'linked_merchant' | 'payee' | 'booking_text'>): BrandId | null {
	const own = tx.custom_name ? brandFor(tx.custom_name) : null;
	return own ?? brandFor(tx.linked_merchant || tx.payee || tx.booking_text);
}
