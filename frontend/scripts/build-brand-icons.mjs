/**
 * Writes src/lib/brands/icons.ts and arcticons.ts, the bundled logos of well-known payees. The Arcticons
 * logos are a separate file because their licence (CC BY-SA 4.0) asks for the same licence on changes.
 *
 * The icon packages are deliberately not listed in package.json, the generated files are committed.
 * To regenerate them (after `npm ci` in frontend/):
 *
 *   npm install --no-save simple-icons@16.41.0 @fortawesome/free-brands-svg-icons@7.3.1 @iconify-json/arcticons@1.2.64 && node scripts/build-brand-icons.mjs
 *
 * See "Adding a brand logo" in CONTRIBUTING.md and THIRD_PARTY_NOTICES.md for the licences.
 */
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import * as prettier from 'prettier';
import * as simpleIcons from 'simple-icons';
import * as fontAwesome from '@fortawesome/free-brands-svg-icons';

/** brandId -> Simple Icons slug */
const SIMPLE_ICONS = {
	rewe: 'rewe',
	edeka: 'edeka',
	lidl: 'lidl',
	aldiNord: 'aldinord',
	aldiSued: 'aldisud',
	kaufland: 'kaufland',
	penny: 'penny',
	netto: 'netto',
	globus: 'globus',
	dm: 'dm',
	rossmann: 'rossmann',
	mueller: 'muller',
	ikea: 'ikea',
	mediamarkt: 'mediamarkt',
	saturn: 'saturn',
	zalando: 'zalando',
	otto: 'otto',
	ebay: 'ebay',
	kleinanzeigen: 'kleinanzeigen',
	vinted: 'vinted',
	etsy: 'etsy',
	aliexpress: 'aliexpress',
	hm: 'handm',
	zara: 'zara',
	uniqlo: 'uniqlo',
	nike: 'nike',
	adidas: 'adidas',
	puma: 'puma',
	hellofresh: 'hellofresh',
	mcdonalds: 'mcdonalds',
	burgerking: 'burgerking',
	kfc: 'kfc',
	starbucks: 'starbucks',
	ubereats: 'ubereats',
	justeat: 'justeat',
	paypal: 'paypal',
	klarna: 'klarna',
	n26: 'n26',
	revolut: 'revolut',
	wise: 'wise',
	commerzbank: 'commerzbank',
	deutschebank: 'deutschebank',
	sparkasse: 'sparkasse',
	westernunion: 'westernunion',
	payback: 'payback',
	netflix: 'netflix',
	spotify: 'spotify',
	dazn: 'dazn',
	sky: 'sky',
	audible: 'audible',
	youtube: 'youtube',
	twitch: 'twitch',
	crunchyroll: 'crunchyroll',
	deezer: 'deezer',
	soundcloud: 'soundcloud',
	paramountplus: 'paramountplus',
	apple: 'apple',
	google: 'google',
	googleplay: 'googleplay',
	dropbox: 'dropbox',
	github: 'github',
	claude: 'claude',
	perplexity: 'perplexity',
	duolingo: 'duolingo',
	notion: 'notion',
	discord: 'discord',
	jetbrains: 'jetbrains',
	figma: 'figma',
	cloudflare: 'cloudflare',
	hetzner: 'hetzner',
	ionos: 'ionos',
	ovh: 'ovh',
	digitalocean: 'digitalocean',
	namecheap: 'namecheap',
	godaddy: 'godaddy',
	nordvpn: 'nordvpn',
	expressvpn: 'expressvpn',
	mullvad: 'mullvad',
	proton: 'proton',
	bitwarden: 'bitwarden',
	patreon: 'patreon',
	kofi: 'kofi',
	kickstarter: 'kickstarter',
	steam: 'steam',
	playstation: 'playstation',
	epicgames: 'epicgames',
	ea: 'ea',
	ubisoft: 'ubisoft',
	riotgames: 'riotgames',
	rockstargames: 'rockstargames',
	telekom: 'deutschetelekom',
	vodafone: 'vodafone',
	o2: 'o2',
	einsundeins: '1and1',
	deutschebahn: 'deutschebahn',
	bvg: 'bvg',
	nextbike: 'nextbike',
	uber: 'uber',
	shell: 'shell',
	aral: 'aral',
	jet: 'jet',
	tesla: 'tesla',
	lufthansa: 'lufthansa',
	ryanair: 'ryanair',
	wizzair: 'wizzair',
	tui: 'tui',
	airbnb: 'airbnb',
	booking: 'bookingdotcom',
	expedia: 'expedia',
	hotelscom: 'hotelsdotcom',
	tripadvisor: 'tripadvisor',
	hilton: 'hilton',
	marriott: 'marriott',
	dhl: 'dhl',
	dpd: 'dpd',
	hermes: 'hermes',
	ups: 'ups',
	fedex: 'fedex',
	samsung: 'samsung',
	bosch: 'bosch',
	siemens: 'siemens',
	garmin: 'garmin',
	strava: 'strava',
	komoot: 'komoot',
	peloton: 'peloton',
	fitbit: 'fitbit',
	deutschepost: 'deutschepost',
	picnic: 'picnic',
	barclays: 'barclays',
	ticketmaster: 'ticketmaster',
	trivago: 'trivago',
	bunq: 'bunq',
	tado: 'tado',
	roblox: 'roblox',
	surfshark: 'surfshark',
	headspace: 'headspace',
	tinder: 'tinder',
	klm: 'klm',
	sonos: 'sonos',
	ring: 'ring',
	coinbase: 'coinbase',
	binance: 'binance',
	mubi: 'mubi',
	xing: 'xing',
	threema: 'threema',
	audi: 'audi',
	bmw: 'bmw',
	volkswagen: 'volkswagen',
	renault: 'renault',
	seat: 'seat',
	carrefour: 'carrefour',
	airfrance: 'airfrance',
	britishairways: 'britishairways',
	turkishairlines: 'turkishairlines',
	tidal: 'tidal',
	plex: 'plex',
	stripe: 'stripe',
	shopify: 'shopify',
	bandcamp: 'bandcamp',
	telegram: 'telegram',
	substack: 'substack',
	nextcloud: 'nextcloud',
	freenet: 'freenet',
	onepassword: '1password',
	tacobell: 'tacobell',
	tripcom: 'tripdotcom',
	opel: 'opel',
	galaxus: 'galaxus'
};

/** brandId -> Font Awesome Free brand export; Font Awesome has no brand colours, so they are set here */
const FONT_AWESOME = {
	amazon: { icon: 'faAmazon', title: 'Amazon', color: '#FF9900' },
	microsoft: { icon: 'faMicrosoft', title: 'Microsoft', color: '#5E5E5E' },
	xbox: { icon: 'faXbox', title: 'Xbox', color: '#107C10' },
	openai: { icon: 'faOpenai', title: 'OpenAI', color: '#000000' }
};

/** brandId -> Arcticons icon name; Arcticons has no brand colours, so they are set here */
const ARCTICONS = {
	bauhaus: { icon: 'bauhaus', title: 'Bauhaus', color: '#D50C2D' },
	hornbach: { icon: 'hornbach', title: 'Hornbach', color: '#F7941D' },
	toom: { icon: 'toom', title: 'toom', color: '#D3121C' },
	hagebau: { icon: 'hagebau', title: 'hagebau', color: '#E2001A' },
	decathlon: { icon: 'decathlon', title: 'Decathlon', color: '#3643BA' },
	disneyplus: { icon: 'disney', title: 'Disney+', color: '#0E2A63' },
	wolt: { icon: 'wolt', title: 'Wolt', color: '#009DE0' },
	tchibo: { icon: 'tchibo', title: 'Tchibo', color: '#0B2A63' },
	vattenfall: { icon: 'vattenfall', title: 'Vattenfall', color: '#1E324F' },
	ing: { icon: 'ing', title: 'ING', color: '#FF6200' },
	douglas: { icon: 'douglas', title: 'Douglas', color: '#9BDCCC' },
	thalia: { icon: 'thalia', title: 'Thalia', color: '#00755E' },
	canda: { icon: 'c-and-a', title: 'C&A', color: '#E30613' },
	congstar: { icon: 'congstar', title: 'congstar', color: '#000000' },
	sixt: { icon: 'sixt', title: 'SIXT', color: '#FF5F00' },
	flixbus: { icon: 'flixbus', title: 'FlixBus', color: '#73D700' },
	bolt: { icon: 'bolt', title: 'Bolt', color: '#34D186' },
	subway: { icon: 'subway', title: 'Subway', color: '#008938' },
	totalenergies: { icon: 'total-energies', title: 'TotalEnergies', color: '#ED0000' },
	temu: { icon: 'temu', title: 'Temu', color: '#FB7701' },
	shein: { icon: 'shein', title: 'SHEIN', color: '#000000' },
	tk: { icon: 'tk', title: 'Techniker Krankenkasse', color: '#0090D7' },
	traderepublic: { icon: 'traderepublic', title: 'Trade Republic', color: '#000000' },
	nintendo: { icon: 'nintendo', title: 'Nintendo', color: '#E60012' },
	adobe: { icon: 'adobe-creative-cloud', title: 'Adobe', color: '#DA1F26' },
	gls: { icon: 'gls', title: 'GLS', color: '#061AB1' },
	glsbank: { icon: 'gls-banking', title: 'GLS Bank', color: '#1A8F3C' },
	postbank: { icon: 'postbank', title: 'Postbank', color: '#FFCC00' },
	comdirect: { icon: 'comdirect', title: 'comdirect', color: '#FFF500' },
	consorsbank: { icon: 'consorsbank', title: 'Consorsbank', color: '#0080A6' },
	dennsbio: { icon: 'denns-bio', title: 'Denns BioMarkt', color: '#76B82A' },
	aboutyou: { icon: 'about-you', title: 'About You', color: '#000000' },
	galeria: { icon: 'galeria', title: 'Galeria', color: '#007A53' },
	check24: { icon: 'check24', title: 'CHECK24', color: '#063773' },
	axa: { icon: 'axa', title: 'AXA', color: '#00008F' },
	aok: { icon: 'meine-aok', title: 'AOK', color: '#005E3F' },
	fitx: { icon: 'fitx', title: 'FitX', color: '#FF6600' },
	urbansports: { icon: 'urbansports', title: 'Urban Sports Club', color: '#0040FF' },
	wow: { icon: 'wow', title: 'WOW', color: '#2B0A52' },
	magentatv: { icon: 'magentatv', title: 'MagentaTV', color: '#E20074' },
	rtlplus: { icon: 'rtl-plus', title: 'RTL+', color: '#FA002E' },
	joyn: { icon: 'joyn', title: 'Joyn', color: '#0A0A0A' },
	waiputv: { icon: 'waiputv', title: 'waipu.tv', color: '#1D1D3B' },
	eurowings: { icon: 'eurowings', title: 'Eurowings', color: '#97004C' },
	miles: { icon: 'miles', title: 'MILES', color: '#00A0FF' },
	sharenow: { icon: 'share-now', title: 'SHARE NOW', color: '#009EE3' },
	voi: { icon: 'voi', title: 'Voi', color: '#F46C63' },
	lime: { icon: 'lime', title: 'Lime', color: '#00DE00' },
	tier: { icon: 'tier', title: 'TIER', color: '#0E1A50' },
	hvv: { icon: 'hvv', title: 'hvv', color: '#E10019' },
	flink: { icon: 'flink', title: 'Flink', color: '#E31C79' },
	dominos: { icon: 'dominos', title: "Domino's", color: '#006491' },
	pizzahut: { icon: 'pizzahut', title: 'Pizza Hut', color: '#C8102E' },
	dunkin: { icon: 'dunkin-donuts', title: "Dunkin'", color: '#FF671F' },
	shopapotheke: { icon: 'shop-apotheke-redcare', title: 'Shop Apotheke', color: '#E4002B' },
	scalable: { icon: 'scalable', title: 'Scalable Capital', color: '#000000' },
	bitpanda: { icon: 'bitpanda', title: 'Bitpanda', color: '#27D17F' },
	santander: { icon: 'santander', title: 'Santander', color: '#EC0000' },
	norisbank: { icon: 'norisbank', title: 'norisbank', color: '#003D8F' },
	jdsports: { icon: 'jd-sports', title: 'JD Sports', color: '#000000' },
	rebuy: { icon: 'rebuy', title: 'rebuy', color: '#FF6B57' },
	momox: { icon: 'momox', title: 'momox', color: '#00A28A' },
	backmarket: { icon: 'back-market', title: 'Back Market', color: '#000000' },
	ionity: { icon: 'ionity', title: 'IONITY', color: '#1B1B3A' },
	c24: { icon: 'c24-bank', title: 'C24 Bank', color: '#005EA8' },
	autoscout24: { icon: 'autoscout24', title: 'AutoScout24', color: '#FF7500' },
	mobilede: { icon: 'mobile-de', title: 'mobile.de', color: '#FF5A00' },
	immoscout24: { icon: 'immoscout24', title: 'ImmoScout24', color: '#00C4B3' },
	immowelt: { icon: 'immowelt', title: 'immowelt', color: '#FFB200' },
	simyo: { icon: 'simyo', title: 'simyo', color: '#FF7F00' },
	fraenk: { icon: 'fraenk', title: 'fraenk', color: '#00C8AA' },
	minecraft: { icon: 'minecraft', title: 'Minecraft', color: '#3C8527' },
	easypark: { icon: 'easypark', title: 'EasyPark', color: '#0060FF' },
	cleverfit: { icon: 'clever-fit', title: 'clever fit', color: '#009FE3' },
	vrr: { icon: 'vrr-bus-and-bahn', title: 'VRR', color: '#97BF0D' },
	mvg: { icon: 'mvg-fahrinfo', title: 'MVG', color: '#0065AE' },
	eon: { icon: 'mein-eon', title: 'E.ON', color: '#EA1B0A' },
	blinkist: { icon: 'blinkist', title: 'Blinkist', color: '#00B264' },
	babbel: { icon: 'babbel', title: 'Babbel', color: '#FF6A00' },
	dkb: { icon: 'dkbbanking', title: 'DKB', color: '#148DEA' },
	eurostar: { icon: 'eurostar', title: 'Eurostar', color: '#00286A' },
	blablacar: { icon: 'blabla', title: 'BlaBlaCar', color: '#00AFF5' },
	stadtmobil: { icon: 'stadtmobil', title: 'stadtmobil', color: '#FF8200' },
	cambio: { icon: 'cambio', title: 'cambio', color: '#F18700' },
	sephora: { icon: 'sephora', title: 'Sephora', color: '#000000' },
	mango: { icon: 'mango', title: 'Mango', color: '#000000' },
	nespresso: { icon: 'nespresso', title: 'Nespresso', color: '#000000' },
	deutschlandcard: { icon: 'deutschlandcard', title: 'DeutschlandCard', color: '#D1001F' },
	lottoland: { icon: 'lottoland', title: 'Lottoland', color: '#00874E' },
	smartbroker: { icon: 'smartbroker', title: 'Smartbroker+', color: '#0A2240' },
	finanzennetzero: { icon: 'finanzen-net-zero', title: 'finanzen.net zero', color: '#002D4B' },
	etoro: { icon: 'etoro', title: 'eToro', color: '#13C636' },
	degiro: { icon: 'degiro', title: 'DEGIRO', color: '#009FDF' },
	kraken: { icon: 'kraken', title: 'Kraken', color: '#5841D8' },
	outbank: { icon: 'outbank', title: 'Outbank', color: '#F36F21' },
	unicredit: { icon: 'unicredit', title: 'UniCredit', color: '#E2001A' },
	ryd: { icon: 'ryd', title: 'ryd', color: '#00A3E0' },
	chargepoint: { icon: 'chargepoint', title: 'ChargePoint', color: '#FF6A13' },
	freeletics: { icon: 'freeletics', title: 'Freeletics', color: '#000000' },
	gymshark: { icon: 'gymshark', title: 'Gymshark', color: '#000000' },
	agoda: { icon: 'agoda', title: 'Agoda', color: '#5392F9' },
	trainline: { icon: 'trainline', title: 'Trainline', color: '#00A88F' },
	omio: { icon: 'omio', title: 'Omio', color: '#132968' },
	dott: { icon: 'dott', title: 'Dott', color: '#F5C500' },
	readly: { icon: 'readly', title: 'Readly', color: '#00B398' },
	tolino: { icon: 'tolino', title: 'tolino', color: '#C4161C' },
	linkedin: { icon: 'linkedin', title: 'LinkedIn', color: '#0A66C2' },
	stepstone: { icon: 'stepstone', title: 'Stepstone', color: '#0C2577' },
	heise: { icon: 'heise-online', title: 'heise online', color: '#1F1F1F' },
	zeit: { icon: 'zeit-online', title: 'ZEIT ONLINE', color: '#000000' },
	alza: { icon: 'alza', title: 'Alza', color: '#0C4DA2' },
	eneba: { icon: 'eneba', title: 'Eneba', color: '#6B3FA0' }
};

const round = (value) => Math.round(value * 1000) / 1000;

/** Path data of one SVG element of an Arcticons icon, with an absolute start so that they can be joined */
function toPath(tag, attributes) {
	const number = (name, fallback) => {
		const value = attributes[name] === undefined ? fallback : Number(attributes[name]);
		if (!Number.isFinite(value)) throw new Error(`<${tag}> without a number in "${name}"`);
		return value;
	};

	let angle = 0;
	let centre = [0, 0];
	if (attributes.transform !== undefined) {
		const rotation = /^rotate\(([-\d.]+) ([-\d.]+) ([-\d.]+)\)$/.exec(attributes.transform);
		if (!rotation || !['rect', 'circle', 'ellipse'].includes(tag))
			throw new Error(`unsupported transform "${attributes.transform}" on <${tag}>`);
		angle = Number(rotation[1]);
		centre = [Number(rotation[2]), Number(rotation[3])];
	}
	const point = (x, y) => {
		const [sin, cos] = [Math.sin((angle * Math.PI) / 180), Math.cos((angle * Math.PI) / 180)];
		const [dx, dy] = [x - centre[0], y - centre[1]];
		return `${round(centre[0] + dx * cos - dy * sin)} ${round(centre[1] + dx * sin + dy * cos)}`;
	};

	if (tag === 'path') {
		const start = /^\s*[Mm]\s*([-+]?(?:\d*\.)?\d+)[\s,]*([-+]?(?:\d*\.)?\d+)[\s,]*/.exec(attributes.d ?? '');
		if (!start) throw new Error('<path> does not start with a move');
		let rest = attributes.d.slice(start[0].length);
		// Further pairs after a relative move are relative lines
		if (/^[-+.\d]/.test(rest)) rest = (attributes.d.trim().startsWith('m') ? 'l' : 'L') + rest;
		return `M${start[1]} ${start[2]}${rest}`;
	}
	if (tag === 'circle' || tag === 'ellipse') {
		const [cx, cy] = [number('cx', 0), number('cy', 0)];
		const rx = number(tag === 'circle' ? 'r' : 'rx');
		const ry = number(tag === 'circle' ? 'r' : 'ry');
		const arc = (x) => `A${rx} ${ry} ${angle} 1 0 ${point(x, cy)}`;
		return `M${point(cx - rx, cy)}${arc(cx + rx)}${arc(cx - rx)}Z`;
	}
	if (tag === 'rect') {
		const [x, y, width, height] = [number('x', 0), number('y', 0), number('width'), number('height')];
		const rx = Math.min(number('rx', number('ry', 0)), width / 2);
		const ry = Math.min(number('ry', rx), height / 2);
		const line = (px, py) => `L${point(px, py)}`;
		const corner = (px, py) => (rx && ry ? `A${rx} ${ry} ${angle} 0 1 ${point(px, py)}` : '');
		return [
			`M${point(x + rx, y)}`,
			line(x + width - rx, y),
			corner(x + width, y + ry),
			line(x + width, y + height - ry),
			corner(x + width - rx, y + height),
			line(x + rx, y + height),
			corner(x, y + height - ry),
			line(x, y + ry),
			corner(x + rx, y),
			'Z'
		].join('');
	}
	if (tag === 'line') return `M${number('x1', 0)} ${number('y1', 0)}L${number('x2', 0)} ${number('y2', 0)}`;
	if (tag === 'polyline' || tag === 'polygon') {
		const values = (attributes.points ?? '')
			.trim()
			.split(/[\s,]+/)
			.map(Number);
		if (values.length < 4 || values.length % 2 || !values.every(Number.isFinite)) throw new Error(`bad points on <${tag}>`);
		return `M${values.slice(0, 2).join(' ')}L${values.slice(2).join(' ')}${tag === 'polygon' ? 'Z' : ''}`;
	}
	throw new Error(`unsupported element <${tag}>`);
}

// "class" has no styles attached and "stroke-dashoffset" no dashes, both without effect
const KNOWN_ATTRIBUTES = new Set(
	'd cx cy r rx ry x y width height x1 y1 x2 y2 points transform fill stroke stroke-linecap stroke-linejoin stroke-dashoffset class'.split(
		' '
	)
);

/**
 * The body of an Arcticons icon as one path to stroke and, for filled shapes such as dots, one to fill.
 * Filled shapes are part of both, so that dots are not thinner than the lines.
 */
function convertBody(body) {
	const stroked = [];
	const filled = [];
	const groups = [{}];
	for (const [element, closing, tag, text, empty] of body.matchAll(/<(\/?)([\w-]+)([^<>]*?)(\/?)>|[^\s]/g)) {
		if (tag === undefined) throw new Error(`unexpected "${element}" between elements`);
		if (closing) {
			if (tag === 'g') groups.pop();
			continue;
		}
		const own = Object.fromEntries([...text.matchAll(/([\w:-]+)="([^"]*)"/g)].map(([, name, value]) => [name, value]));
		const unknown = Object.keys(own).find((name) => !KNOWN_ATTRIBUTES.has(name));
		if (unknown) throw new Error(`unsupported attribute "${unknown}" on <${tag}>`);
		if (tag === 'g') {
			if (own.transform !== undefined) throw new Error('unsupported transform on <g>');
			if (!empty) groups.push({ ...groups.at(-1), ...own });
			continue;
		}
		const attributes = { ...groups.at(-1), ...own };
		const path = toPath(tag, attributes);
		// SVG fills by default
		const fill = attributes.fill !== 'none';
		if (!fill && (attributes.stroke ?? 'none') === 'none') throw new Error(`invisible <${tag}>`);
		stroked.push(path);
		if (fill) filled.push(path);
	}
	return { path: stroked.join(''), ...(filled.length && { fillPath: filled.join('') }) };
}

/** Licences a single Simple Icons entry may carry in place of the CC0 of the package */
const ALLOWED_LICENSES = new Set(['CC0-1.0']);

const root = new URL('../', import.meta.url);
const version = (name) => JSON.parse(readFileSync(new URL(`node_modules/${name}/package.json`, root), 'utf8')).version;

const bySlug = new Map(Object.values(simpleIcons).map((icon) => [icon.slug, icon]));
const icons = {};
const errors = [];

for (const [id, slug] of Object.entries(SIMPLE_ICONS)) {
	const icon = bySlug.get(slug);
	if (!icon) errors.push(`${id}: no Simple Icons entry with slug "${slug}"`);
	else if (icon.license && !ALLOWED_LICENSES.has(icon.license.type))
		errors.push(`${id}: "${slug}" has the licence "${icon.license.type}", which is not allowed`);
	else icons[id] = { title: icon.title, color: `#${icon.hex}`, path: icon.path };
}

for (const [id, { icon: name, title, color }] of Object.entries(FONT_AWESOME)) {
	const definition = fontAwesome[name];
	if (!definition) {
		errors.push(`${id}: no Font Awesome brand icon "${name}"`);
		continue;
	}
	const [width, height, , , path] = definition.icon;
	icons[id] = { title, color, path, viewBox: `0 0 ${width} ${height}` };
}

const arcticonsSet = JSON.parse(readFileSync(new URL('node_modules/@iconify-json/arcticons/icons.json', root), 'utf8'));
const arcticons = {};

for (const [id, { icon: name, title, color }] of Object.entries(ARCTICONS)) {
	const definition = arcticonsSet.icons[name];
	if (!definition) {
		errors.push(`${id}: no Arcticons icon "${name}"`);
		continue;
	}
	if (id in icons) errors.push(`${id}: has an icon from two sources`);
	const viewBox = `0 0 ${definition.width ?? arcticonsSet.width ?? 48} ${definition.height ?? arcticonsSet.height ?? 48}`;
	try {
		arcticons[id] = { title, color, ...convertBody(definition.body), viewBox, stroke: true };
	} catch (error) {
		errors.push(`${id}: "${name}": ${error.message}`);
	}
}

if (errors.length) {
	console.error(errors.join('\n'));
	process.exit(1);
}

const simpleIconsNotice = `- Simple Icons ${version('simple-icons')} (https://simpleicons.org), CC0 1.0
- Font Awesome Free ${version('@fortawesome/free-brands-svg-icons')} (https://fontawesome.com) by Fonticons, Inc., CC BY 4.0
  (https://creativecommons.org/licenses/by/4.0/), converted to path data: ${Object.keys(FONT_AWESOME).join(', ')}`;

const arcticonsNotice = `- Arcticons ${version('@iconify-json/arcticons')} (https://arcticons.com) by Donnnno and contributors, CC BY-SA 4.0
  (https://creativecommons.org/licenses/by-sa/4.0/). Changes: converted to path data, stroke width and colours
  changed. The converted icons (frontend/src/lib/brands/arcticons.ts) are licensed under CC BY-SA 4.0:
  ${Object.keys(arcticons).join(', ')}`;

const notice = `Brand icons bundled with Budgie. All trademarks belong to their owners.

${simpleIconsNotice}
${arcticonsNotice}
`;

const comment = (text) => text.replace(/^/gm, '// ').replace(/ +$/gm, '');
const ids = (object) =>
	Object.keys(object)
		.map((id) => JSON.stringify(id))
		.join(' | ');

const source = `// Generated by scripts/build-brand-icons.mjs, do not edit.
//
// Brand icons bundled with Budgie. All trademarks belong to their owners.
//
${comment(simpleIconsNotice)}
//
// The icons from Arcticons are in arcticons.ts, under their own licence. See THIRD_PARTY_NOTICES.md.

import { ARCTICONS, type ArcticonsId } from '#lib/brands/arcticons.ts';

export interface BrandIcon {
	title: string;
	/** Brand colour as #RRGGBB */
	color: string;
	/** SVG path data */
	path: string;
	/** Defaults to "0 0 24 24" */
	viewBox?: string;
	/** The path is a line drawing to be stroked, not filled */
	stroke?: true;
	/** Parts of a line drawing that are filled as well */
	fillPath?: string;
}

export type BrandId = ArcticonsId | ${ids(icons)};

const OWN_ICONS: Record<Exclude<BrandId, ArcticonsId>, BrandIcon> = ${JSON.stringify(icons)};

export const ICONS: Record<BrandId, BrandIcon> = { ...OWN_ICONS, ...ARCTICONS };
`;

const arcticonsSource = `// Generated by scripts/build-brand-icons.mjs, do not edit.
//
// Licence of this file: CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/), not the MIT licence
// of the rest of Budgie. All trademarks belong to their owners.
//
// Icons from Arcticons ${version('@iconify-json/arcticons')} by Donnnno and contributors, https://arcticons.com
// Changes: converted to path data, stroke width and colours changed.
//
// See THIRD_PARTY_NOTICES.md.

import type { BrandIcon } from '#lib/brands/icons.ts';

export type ArcticonsId = ${ids(arcticons)};

export const ARCTICONS: Record<ArcticonsId, BrandIcon> = ${JSON.stringify(arcticons)};
`;

async function write(path, content) {
	const target = fileURLToPath(new URL(path, root));
	const options = await prettier.resolveConfig(target);
	writeFileSync(target, await prettier.format(content, { ...options, parser: 'typescript' }));
}

await write('src/lib/brands/icons.ts', source);
await write('src/lib/brands/arcticons.ts', arcticonsSource);
// Minifying drops comments, so the app also serves the attribution as a file
writeFileSync(new URL('static/brand-icons.txt', root), notice);
console.log(`Wrote ${Object.keys(icons).length} icons and ${Object.keys(arcticons).length} Arcticons icons`);
