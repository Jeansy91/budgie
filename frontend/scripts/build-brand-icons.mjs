/**
 * Writes src/lib/brands/icons.ts, the bundled logos of well-known payees.
 *
 * The icon packages are deliberately not listed in package.json, the generated file is committed.
 * To regenerate it (after `npm ci` in frontend/):
 *
 *   npm install --no-save simple-icons@16.41.0 @fortawesome/free-brands-svg-icons@7.3.1 && node scripts/build-brand-icons.mjs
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
	fitbit: 'fitbit'
};

/** brandId -> Font Awesome Free brand export; Font Awesome has no brand colours, so they are set here */
const FONT_AWESOME = {
	amazon: { icon: 'faAmazon', title: 'Amazon', color: '#FF9900' },
	microsoft: { icon: 'faMicrosoft', title: 'Microsoft', color: '#5E5E5E' },
	xbox: { icon: 'faXbox', title: 'Xbox', color: '#107C10' },
	openai: { icon: 'faOpenai', title: 'OpenAI', color: '#000000' }
};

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

if (errors.length) {
	console.error(errors.join('\n'));
	process.exit(1);
}

const notice = `Brand icons bundled with Budgie. All trademarks belong to their owners.

- Simple Icons ${version('simple-icons')} (https://simpleicons.org), CC0 1.0
- Font Awesome Free ${version('@fortawesome/free-brands-svg-icons')} (https://fontawesome.com) by Fonticons, Inc., CC BY 4.0
  (https://creativecommons.org/licenses/by/4.0/), converted to path data: ${Object.keys(FONT_AWESOME).join(', ')}
`;

const source = `// Generated by scripts/build-brand-icons.mjs, do not edit.
//
${notice.trimEnd().replace(/^/gm, '// ').replace(/ +$/gm, '')}
//
// See THIRD_PARTY_NOTICES.md.

export interface BrandIcon {
	title: string;
	/** Brand colour as #RRGGBB */
	color: string;
	/** SVG path data */
	path: string;
	/** Defaults to "0 0 24 24" */
	viewBox?: string;
}

export type BrandId = ${Object.keys(icons)
	.map((id) => JSON.stringify(id))
	.join(' | ')};

export const ICONS: Record<BrandId, BrandIcon> = ${JSON.stringify(icons)};
`;

const target = fileURLToPath(new URL('src/lib/brands/icons.ts', root));
const options = await prettier.resolveConfig(target);
writeFileSync(target, await prettier.format(source, { ...options, parser: 'typescript' }));
// Minifying drops comments, so the app also serves the attribution as a file
writeFileSync(new URL('static/brand-icons.txt', root), notice);
console.log(`Wrote ${Object.keys(icons).length} icons to ${target}`);
