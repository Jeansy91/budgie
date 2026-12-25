/**
 * Recognizes well-known companies in payee names, to show their logo.
 *
 * Names are normalized and compared as whole words, never as substrings. A brand has
 * - `phrases`: distinctive enough to match anywhere in a name, and/or
 * - `strict` names: also ordinary words, first names or surnames ("Otto", "Penny"). They only count
 *   at the start of the name (behind card or payment prefixes), either as the complete name or
 *   followed by a legal form, a business word or a number. Brands with `card` need none of that
 *   directly behind a card prefix ("VISA ZARA BERLIN"), where the name is a merchant.
 *
 * If several brands occur in one name, the lowest tier wins:
 * 0. products that would otherwise be taken for their parent (Uber Eats, Google Play)
 * 1. merchants and everything else
 * 2. companies that also bill or sell for others (Amazon, Google, Apple, Microsoft, Uber)
 * 3. payment services (PayPal, Klarna), so that "PAYPAL *SPOTIFY" is Spotify
 * Within a tier the brand named first wins, then the longer match.
 */
import type { Transaction } from '#lib/types.ts';
import type { BrandId } from '#lib/brands/icons.ts';

export interface BrandRule {
	phrases?: string[];
	strict?: string[];
	/** Default 1 */
	tier?: 0 | 1 | 2 | 3;
	/** Names containing one of these belong to another company */
	except?: string[];
	/** Behind a card prefix a strict name counts whatever follows it (city, branch, truncated text) */
	card?: boolean;
}

/** All phrases and names are written in the normalized form, see normalize() */
export const BRAND_RULES: Record<BrandId, BrandRule> = {
	rewe: { phrases: ['rewe'] },
	edeka: { phrases: ['edeka'] },
	lidl: { phrases: ['lidl'] },
	aldiNord: { phrases: ['aldi nord'] },
	aldiSued: { phrases: ['aldi sued', 'aldi sud'] },
	kaufland: { phrases: ['kaufland'] },
	penny: { strict: ['penny'], except: ['penny lane'], card: true },
	// "Netto ApS" (also trading as "Netto Deutschland") is a different company with another logo
	netto: { phrases: ['netto marken'], strict: ['netto'], except: ['netto aps', 'netto deutschland'], card: true },
	globus: {
		phrases: ['globus baumarkt', 'globus handelshof'],
		strict: ['globus'],
		except: ['globus reisen', 'globus apotheke'],
		card: true
	},
	dm: { phrases: ['dm drogerie', 'dm drogeriemarkt'], strict: ['dm'], card: true },
	rossmann: { phrases: ['dirk rossmann', 'rossmann drogerie'], strict: ['rossmann'], card: true },
	// A common surname: only names that clearly mean the drugstore
	mueller: {
		phrases: ['mueller handels', 'mueller holding', 'drogerie mueller', 'mueller drogerie', 'mueller drogeriemarkt', 'mueller sagt danke']
	},
	ikea: { phrases: ['ikea'] },
	mediamarkt: { phrases: ['media markt', 'mediamarkt'] },
	saturn: { phrases: ['saturn electro'], strict: ['saturn'], card: true },
	zalando: { phrases: ['zalando'] },
	otto: { strict: ['otto'] },
	ebay: { phrases: ['ebay'] },
	kleinanzeigen: { phrases: ['ebay kleinanzeigen'], strict: ['kleinanzeigen'] },
	vinted: { phrases: ['vinted'] },
	etsy: { phrases: ['etsy'] },
	aliexpress: { phrases: ['aliexpress', 'ali express'] },
	hm: { phrases: ['hennes and mauritz'], strict: ['h and m'], card: true },
	zara: { strict: ['zara'], card: true },
	uniqlo: { phrases: ['uniqlo'] },
	nike: { strict: ['nike'], card: true },
	adidas: { phrases: ['adidas'] },
	puma: { strict: ['puma'], card: true },
	hellofresh: { phrases: ['hellofresh', 'hello fresh'] },
	// "McDonald" alone is also a surname
	mcdonalds: { phrases: ['mcdonalds', 'mcdonald s', 'mc donalds', 'mc donald s'], strict: ['mcdonald'], card: true },
	burgerking: { phrases: ['burger king', 'burgerking'] },
	kfc: { phrases: ['kfc'] },
	starbucks: { phrases: ['starbucks'] },
	ubereats: { phrases: ['uber eats', 'ubereats'], tier: 0 },
	justeat: { phrases: ['just eat', 'lieferando', 'takeaway com'] },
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
	apple: { phrases: ['apple com bill', 'itunes'], strict: ['apple'], tier: 2, card: true },
	google: { phrases: ['google payment', 'google ireland', 'google cloud', 'google one'], strict: ['google'], tier: 2 },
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
	steam: { phrases: ['steampowered', 'steamgames', 'steam games', 'steam purchase', 'valve'], strict: ['steam'] },
	playstation: { phrases: ['playstation', 'sony interactive'] },
	epicgames: { phrases: ['epic games'] },
	ea: { phrases: ['electronic arts', 'ea swiss'], strict: ['ea'] },
	ubisoft: { phrases: ['ubisoft'] },
	riotgames: { phrases: ['riot games'] },
	rockstargames: { phrases: ['rockstar games'] },
	telekom: { phrases: ['telekom deutschland', 'deutsche telekom'], strict: ['telekom'] },
	vodafone: { phrases: ['vodafone'] },
	o2: { phrases: ['o2', 'telefonica germany'] },
	einsundeins: { phrases: ['1 and 1', '1 und 1', '1und1'] },
	deutschebahn: { phrases: ['deutsche bahn', 'db vertrieb', 'db fernverkehr', 'db regio'], strict: ['bahn de'] },
	bvg: { phrases: ['bvg'] },
	nextbike: { phrases: ['nextbike'] },
	uber: { phrases: ['uber trip'], strict: ['uber'], tier: 2, card: true },
	shell: { phrases: ['shell recharge'], strict: ['shell'], card: true },
	aral: { strict: ['aral'], card: true },
	jet: { strict: ['jet'], except: ['jet ski', 'jet set'], card: true },
	tesla: { strict: ['tesla'], card: true },
	lufthansa: { phrases: ['lufthansa'] },
	ryanair: { phrases: ['ryanair'] },
	wizzair: { phrases: ['wizz air', 'wizzair'] },
	tui: { strict: ['tui'] },
	airbnb: { phrases: ['airbnb'] },
	booking: { phrases: ['booking com', 'booking holdings'] },
	expedia: { phrases: ['expedia'] },
	hotelscom: { phrases: ['hotels com'] },
	tripadvisor: { phrases: ['tripadvisor'] },
	hilton: { phrases: ['hilton hotel', 'hilton garden inn'], strict: ['hilton'], card: true },
	marriott: { phrases: ['marriott hotel'], strict: ['marriott'], card: true },
	dhl: { phrases: ['dhl'] },
	dpd: { phrases: ['dpd'] },
	hermes: { phrases: ['hermes paketshop'], strict: ['hermes'], except: ['hermes paris', 'hermes sellier'], card: true },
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
	openai: { phrases: ['openai', 'chatgpt'] },
	// Shops and food
	bauhaus: { strict: ['bauhaus'], except: ['bauhaus museum', 'bauhaus archiv', 'bauhaus universitaet', 'bauhaus dessau'], card: true },
	// Also a surname and a town
	hornbach: { phrases: ['hornbach baumarkt'], strict: ['hornbach'], card: true },
	toom: { phrases: ['toom baumarkt'], strict: ['toom'], card: true },
	hagebau: { phrases: ['hagebau', 'hagebaumarkt'] },
	decathlon: { phrases: ['decathlon'] },
	tchibo: { phrases: ['tchibo'] },
	// Douglas and Thalia are first names, too
	douglas: { phrases: ['parfuemerie douglas', 'douglas parfuemerie'], strict: ['douglas'], card: true },
	thalia: {
		phrases: ['thalia buecher', 'thalia buchhandlung', 'thalia universitaetsbuchhandlung'],
		strict: ['thalia'],
		except: ['thalia theater'],
		card: true
	},
	canda: { phrases: ['c and a mode'], strict: ['c and a'], card: true },
	temu: { phrases: ['temu'] },
	shein: { phrases: ['shein'] },
	aboutyou: { phrases: ['aboutyou'], strict: ['about you'] },
	galeria: { phrases: ['galeria kaufhof', 'galeria karstadt'], strict: ['galeria'], card: true },
	dennsbio: { phrases: ['denns bio', 'denns biomarkt', 'denn s bio', 'denn s biomarkt'] },
	picnic: { strict: ['picnic'], card: true },
	flink: { phrases: ['flink se'], strict: ['flink'], card: true },
	wolt: { phrases: ['wolt enterprises'], strict: ['wolt'], card: true },
	subway: { phrases: ['subway'] },
	dominos: { phrases: ['dominos pizza', 'domino s pizza'], strict: ['dominos', 'domino s'], card: true },
	pizzahut: { phrases: ['pizza hut', 'pizzahut'] },
	dunkin: { phrases: ['dunkin donuts'], strict: ['dunkin'], card: true },
	tacobell: { phrases: ['taco bell'] },
	nespresso: { phrases: ['nespresso'] },
	shopapotheke: { phrases: ['shop apotheke', 'redcare'] },
	jdsports: { phrases: ['jd sports'] },
	rebuy: { phrases: ['rebuy'] },
	momox: { phrases: ['momox'] },
	backmarket: { phrases: ['back market', 'backmarket'] },
	sephora: { phrases: ['sephora'] },
	galaxus: { phrases: ['galaxus', 'digitec galaxus'] },
	alza: { phrases: ['alza cz', 'alza de'], strict: ['alza'] },
	eneba: { phrases: ['eneba'] },
	mango: { strict: ['mango'] },
	gymshark: { phrases: ['gymshark'] },
	deutschlandcard: { phrases: ['deutschlandcard'] },
	// Banks, brokers and insurance
	ing: { phrases: ['ing diba', 'ing bank'], strict: ['ing'] },
	dkb: { phrases: ['dkb', 'deutsche kreditbank'] },
	comdirect: { phrases: ['comdirect'] },
	consorsbank: { phrases: ['consorsbank'] },
	postbank: { phrases: ['postbank'] },
	norisbank: { phrases: ['norisbank'] },
	santander: { phrases: ['santander'] },
	barclays: { phrases: ['barclays', 'barclaycard'] },
	c24: { phrases: ['c24 bank', 'c24bank'] },
	glsbank: { phrases: ['gls bank', 'gls gemeinschaftsbank'] },
	unicredit: { phrases: ['unicredit', 'hypovereinsbank', 'hypo vereinsbank'] },
	bunq: { phrases: ['bunq'] },
	traderepublic: { phrases: ['trade republic', 'traderepublic'] },
	scalable: { phrases: ['scalable capital'], strict: ['scalable'] },
	smartbroker: { phrases: ['smartbroker'] },
	finanzennetzero: { phrases: ['finanzen net zero', 'finanzen zero'] },
	etoro: { phrases: ['etoro'] },
	degiro: { phrases: ['degiro'] },
	coinbase: { phrases: ['coinbase'] },
	binance: { phrases: ['binance'] },
	kraken: { phrases: ['payward'], strict: ['kraken'] },
	bitpanda: { phrases: ['bitpanda'] },
	outbank: { phrases: ['outbank'] },
	check24: { phrases: ['check24'] },
	axa: { phrases: ['axa versicherung', 'axa versicherungen', 'axa konzern'], strict: ['axa'] },
	tk: { phrases: ['techniker krankenkasse', 'die techniker'] },
	aok: { phrases: ['aok'] },
	// Payment providers that sell for others
	stripe: { phrases: ['stripe payments'], strict: ['stripe'], tier: 3 },
	shopify: { phrases: ['shopify'], tier: 3 },
	// Energy, mobile and parcels
	vattenfall: { phrases: ['vattenfall'] },
	eon: { phrases: ['e on energie', 'eon energie'], strict: ['e on', 'eon'] },
	totalenergies: { phrases: ['totalenergies', 'total energies', 'total tankstelle', 'total service station'] },
	ionity: { phrases: ['ionity'] },
	chargepoint: { phrases: ['chargepoint'] },
	ryd: { strict: ['ryd'] },
	congstar: { phrases: ['congstar'] },
	simyo: { phrases: ['simyo'] },
	fraenk: { phrases: ['fraenk'] },
	freenet: { phrases: ['freenet ag', 'freenet dls', 'freenet tv'], strict: ['freenet'] },
	deutschepost: { phrases: ['deutsche post'] },
	gls: { phrases: ['gls germany', 'general logistics systems'], strict: ['gls'] },
	// Travel and getting around
	flixbus: { phrases: ['flixbus', 'flixtrain'], strict: ['flix'] },
	eurostar: { strict: ['eurostar'] },
	trainline: { phrases: ['trainline', 'thetrainline'] },
	omio: { phrases: ['goeuro'], strict: ['omio'] },
	blablacar: { phrases: ['blablacar', 'bla bla car'] },
	eurowings: { phrases: ['eurowings'] },
	klm: { phrases: ['klm royal dutch'], strict: ['klm'] },
	airfrance: { phrases: ['air france', 'airfrance'] },
	britishairways: { phrases: ['british airways'] },
	turkishairlines: { phrases: ['turkish airlines', 'turk hava yollari'] },
	tripcom: { phrases: ['trip com travel'], strict: ['trip com'] },
	agoda: { phrases: ['agoda'] },
	// Also a surname
	sixt: { phrases: ['sixt rent', 'sixt autovermietung', 'sixt share', 'sixt ride'], strict: ['sixt'], card: true },
	miles: { phrases: ['miles mobility'], strict: ['miles'], except: ['miles and more'], card: true },
	sharenow: { phrases: ['sharenow'], strict: ['share now'] },
	cambio: { phrases: ['cambio carsharing', 'cambio mobilitaetsservice'], strict: ['cambio'] },
	stadtmobil: { phrases: ['stadtmobil'] },
	bolt: { phrases: ['bolt eu', 'bolt operations', 'bolt services', 'bolt food'], strict: ['bolt'], card: true },
	voi: { phrases: ['voi technology', 'voiscooters'], strict: ['voi'], card: true },
	lime: { phrases: ['lime ride', 'lime scooter', 'limebike'], strict: ['lime'], except: ['lime bar'], card: true },
	// "Tier" is German for animal
	tier: { phrases: ['tier mobility'] },
	dott: { phrases: ['emtransit'], strict: ['dott'] },
	easypark: { phrases: ['easypark'] },
	hvv: { phrases: ['hvv', 'hamburger verkehrsverbund'] },
	// Other cities have an "MVG", too
	mvg: { phrases: ['muenchner verkehrsgesellschaft'] },
	vrr: { phrases: ['vrr', 'verkehrsverbund rhein ruhr'] },
	// Cars
	audi: { phrases: ['audi ag', 'audi bank', 'audi zentrum'], strict: ['audi'] },
	bmw: { phrases: ['bmw ag', 'bmw bank', 'bmw group'], strict: ['bmw'] },
	volkswagen: { phrases: ['volkswagen', 'vw bank'] },
	renault: { phrases: ['renault bank'], strict: ['renault'] },
	seat: { strict: ['seat'] },
	// Also a surname
	opel: { phrases: ['opel bank', 'opel automobile', 'opel leasing'], strict: ['opel'], card: true },
	carrefour: { phrases: ['carrefour'] },
	// Streaming, media and software
	disneyplus: { phrases: ['disney plus', 'disneyplus'], strict: ['disney'] },
	wow: { phrases: ['sky wow', 'wow tv', 'wowtv'], strict: ['wow'] },
	magentatv: { phrases: ['magentatv', 'magenta tv'] },
	rtlplus: { phrases: ['rtl plus'] },
	joyn: { phrases: ['joyn plus'], strict: ['joyn'] },
	waiputv: { phrases: ['waipu tv', 'waiputv', 'exaring'] },
	tidal: { phrases: ['tidal music'], strict: ['tidal'] },
	plex: { phrases: ['plex pass'], strict: ['plex'] },
	mubi: { phrases: ['mubi'] },
	sonos: { phrases: ['sonos'] },
	// "Ring" is part of many German names
	ring: { phrases: ['ring protect'], strict: ['ring com'] },
	bandcamp: { phrases: ['bandcamp'] },
	readly: { phrases: ['readly'] },
	tolino: { phrases: ['tolino'] },
	blinkist: { phrases: ['blinkist'] },
	babbel: { phrases: ['babbel'] },
	headspace: { phrases: ['headspace'] },
	substack: { phrases: ['substack'] },
	heise: { phrases: ['heise medien', 'heise online', 'heise shop'] },
	zeit: { phrases: ['zeit online', 'zeitverlag', 'zeit verlag'] },
	nintendo: { phrases: ['nintendo'] },
	minecraft: { phrases: ['minecraft'] },
	roblox: { phrases: ['roblox'] },
	adobe: { phrases: ['adobe systems', 'adobe creative'], strict: ['adobe'] },
	nextcloud: { phrases: ['nextcloud'] },
	onepassword: { phrases: ['1password'] },
	surfshark: { phrases: ['surfshark'] },
	telegram: { phrases: ['telegram premium'], strict: ['telegram'] },
	threema: { phrases: ['threema'] },
	tinder: { phrases: ['tinder'] },
	linkedin: { phrases: ['linkedin'] },
	xing: { phrases: ['xing se'], strict: ['xing'] },
	stepstone: { phrases: ['stepstone'] },
	// Leisure, portals and marketplaces
	fitx: { phrases: ['fitx'] },
	cleverfit: { phrases: ['clever fit'] },
	urbansports: { phrases: ['urban sports'] },
	freeletics: { phrases: ['freeletics'] },
	lottoland: { phrases: ['lottoland'] },
	ticketmaster: { phrases: ['ticketmaster'] },
	trivago: { phrases: ['trivago'] },
	autoscout24: { phrases: ['autoscout24', 'autoscout 24'] },
	// Not a phrase: it is also part of "T-Mobile DE"
	mobilede: { strict: ['mobile de'] },
	immoscout24: { phrases: ['immoscout', 'immoscout24', 'immobilienscout24', 'immobilien scout'] },
	immowelt: { phrases: ['immowelt'] },
	tado: { phrases: ['tado gmbh'], strict: ['tado'] }
};

/** Leading words of card payments: what follows is a merchant, never a private person */
const CARD_PREFIXES = new Set(
	'visa mastercard maestro girocard ec debit debitkarte debitkartenzahlung kreditkarte kreditkartenzahlung kreditkartenumsatz kartenzahlung kartenumsatz vpay'.split(
		' '
	)
);
/** Payment services and terminal providers. The latter serve small shops, which may carry a person's name. */
const PAYMENT_PREFIXES = new Set('lastschrift lastschrifteinzug paypal pp klarna sumup zettle sp sq nya iz lsp www'.split(' '));
/** Payment words that name nobody, unlike "PayPal" */
const GENERIC_PAYMENT_WORDS = new Set(['lastschrift', 'lastschrifteinzug']);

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

/** Number of words of the card prefix at `at`; "Karte" only counts behind another one ("EC-Karte") */
function cardPrefixAt(words: string[], at: number, behindCard: boolean): number {
	if (CARD_PREFIXES.has(words[at]) || (behindCard && words[at] === 'karte')) return 1;
	return words[at] === 'v' && words[at + 1] === 'pay' ? 2 : 0;
}

/** How many leading words are prefixes (the last word never is), and whether all of them are card prefixes */
function prefixes(words: string[]): { length: number; card: boolean } {
	let length = 0;
	let behindCard = false;
	let other = false;
	while (length < words.length) {
		let size = cardPrefixAt(words, length, behindCard);
		behindCard = size > 0;
		if (!size && PAYMENT_PREFIXES.has(words[length])) {
			size = 1;
			other = true;
		}
		if (!size || length + size >= words.length) break;
		length += size;
	}
	return { length, card: length > 0 && !other };
}

/** Whether a normalized name is empty or says only how something was paid ("VISA Debitkarte") */
function isGeneric(name: string): boolean {
	const words = name.split(' ').filter(Boolean);
	let at = 0;
	let behindCard = false;
	while (at < words.length) {
		const size = cardPrefixAt(words, at, behindCard);
		behindCard = size > 0;
		if (!size && !GENERIC_PAYMENT_WORDS.has(words[at])) return false;
		at += size || 1;
	}
	return true;
}

/** The name without leading card prefixes, in its original spelling; the last word is always kept */
export function withoutCardPrefixes(name: string): string {
	const found = [...name.matchAll(/[\p{L}\p{M}\p{N}]+/gu)];
	const words = found.map((match) => normalize(match[0]));
	let start = 0;
	let size = cardPrefixAt(words, 0, false);
	while (size && start + size < words.length) {
		start += size;
		size = cardPrefixAt(words, start, true);
	}
	return start ? name.slice(found[start].index) : name;
}

function isStrictMatch(words: string[], strictName: string, anyFollows: boolean): boolean {
	const length = strictName.split(' ').length;
	if (words.slice(0, length).join(' ') !== strictName) return false;
	if (anyFollows) return true;
	const next = words[length];
	if (next === undefined || QUALIFIERS.has(next) || /\d/.test(next)) return true;
	return DOMAIN_ENDINGS.has(next) && words.length === length + 1;
}

interface MatchOptions {
	/** Ignore strict names: for free text */
	phrasesOnly?: boolean;
	/** False: a card prefix does not relax the strict names */
	card?: boolean;
}

export function brandFor(name: string, { phrasesOnly = false, card = true }: MatchOptions = {}): BrandId | null {
	const words = normalize(name).split(' ');
	const text = ` ${words.join(' ')} `;
	const prefix = prefixes(words);
	const stripped = words.slice(prefix.length);
	// Where the stripped name starts inside `text`, to compare positions of strict names and phrases
	const offset = words.slice(0, prefix.length).join(' ').length;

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
		for (const strictName of phrasesOnly ? [] : (rule.strict ?? [])) {
			if (isStrictMatch(stripped, strictName, card && prefix.card && !!rule.card)) consider(offset, strictName.length);
		}
	}
	// TypeScript does not follow the assignments inside consider()
	return (best as { id: BrandId } | null)?.id ?? null;
}

const isPaymentService = (id: BrandId) => BRAND_RULES[id].tier === 3;

/** Whether the name is that of a payment service or starts with it */
function namesPaymentService(name: string, brand: BrandId | null): boolean {
	if (brand) return isPaymentService(brand);
	const words = normalize(name).split(' ');
	const first = words[prefixes(words).length];
	return (Object.keys(BRAND_RULES) as BrandId[]).some((id) => isPaymentService(id) && id === first);
}

/** How PayPal names the merchant in the purpose */
const PURCHASE_WORDING = / (?:einkauf bei|your purchase at) (.*)/;

/** The brand of the merchant named by that wording */
function purchaseBrand(purpose: string): BrandId | null {
	const merchant = ` ${normalize(purpose)} `.match(PURCHASE_WORDING)?.[1];
	return merchant ? brandFor(merchant.trim().split(' ').slice(0, 6).join(' '), { card: false }) : null;
}

/**
 * Logo of a transaction: the own name if it is a brand, otherwise the real merchant behind a payment
 * service, otherwise the payee. An unknown real merchant gets no logo rather than the one of PayPal.
 * The purpose is free text and only read if a payment service names the merchant in it, or if the
 * payee names nobody.
 */
export function txBrand(tx: Pick<Transaction, 'custom_name' | 'linked_merchant' | 'payee' | 'booking_text' | 'purpose'>): BrandId | null {
	const own = tx.custom_name ? brandFor(tx.custom_name) : null;
	if (own) return own;
	if (tx.linked_merchant) return brandFor(tx.linked_merchant);
	const name = tx.payee || tx.booking_text;
	const brand = brandFor(name);
	if (namesPaymentService(name, brand)) return purchaseBrand(tx.purpose) ?? brand;
	if (!brand && isGeneric(normalize(tx.payee))) return brandFor(tx.purpose, { phrasesOnly: true });
	return brand;
}
