/**
 * Turns an uploaded or fetched image into the small PNG the server stores. The server never decodes
 * images; this happens in the browser, which only ever loads them through <img> from a data URL.
 * SVG markup is therefore never inserted into the page or opened as a document: it cannot run
 * scripts or load anything. Data URLs, not blob URLs: a reverse proxy may send a
 * Content-Security-Policy such as "img-src 'self' data:", which blocks the latter.
 */

export const LOGO_SIZE = 256;
export const MAX_SOURCE_BYTES = 5 * 1024 * 1024;

export class LogoImageError extends Error {
	constructor(public reason: 'tooLarge' | 'unreadable') {
		super(reason);
	}
}

export interface Size {
	width: number;
	height: number;
}

/** Fits into LOGO_SIZE × LOGO_SIZE. Raster images are never upscaled, vector images fill the long side. */
export function targetSize(width: number, height: number, vector: boolean): Size {
	if (!(width > 0 && height > 0 && Number.isFinite(width + height))) return { width: LOGO_SIZE, height: LOGO_SIZE };
	const fit = LOGO_SIZE / Math.max(width, height);
	const scale = vector ? fit : Math.min(1, fit);
	return { width: Math.max(1, Math.round(width * scale)), height: Math.max(1, Math.round(height * scale)) };
}

/** Attribute of a start tag, quoted either way */
const attribute = (name: string) => new RegExp(`\\s${name}\\s*=\\s*("[^"]*"|'[^']*')`);

/** A length in pixels or without unit; relative units say nothing about the shape */
function length(value: string | undefined): number {
	const match = /^\s*(\d*\.?\d+)\s*(px|pt|pc|mm|cm|in)?\s*$/.exec(value?.slice(1, -1) ?? '');
	return match ? Number(match[1]) : 0;
}

/**
 * Where the first element starts, after whitespace, declarations, comments and a doctype. Scans with
 * indexOf like `_is_svg` in the backend: a regular expression could backtrack on hostile files.
 */
function rootStart(svg: string): number {
	let at = 0;
	for (;;) {
		at += svg.slice(at).search(/[^\s\ufeff]|$/);
		const head = svg.slice(at, at + 9).toLowerCase();
		let end: string;
		if (head.startsWith('<?')) end = '?>';
		else if (head.startsWith('<!--')) end = '-->';
		else if (head === '<!doctype') {
			const close = svg.indexOf('>', at);
			if (close < 0) return svg.length;
			end = svg.slice(at, close).includes('[') ? ']>' : '>';
		} else return at;
		const found = svg.indexOf(end, at + 2);
		if (found < 0) return svg.length;
		at = found + end.length;
	}
}

/**
 * Gives the root element of an SVG a size of LOGO_SIZE on its long side. Without width and height
 * browsers disagree on how large an <img> is, and some draw nothing into a canvas. The text is
 * edited as a string on purpose: it is never parsed into a document here.
 */
export function sizedSvg(svg: string): string {
	const start = rootStart(svg);
	const root = /^<svg(?=[\s/>])(?:[^>"']|"[^"]*"|'[^']*')*>/i.exec(svg.slice(start))?.[0];
	if (!root) return svg;

	const width = length(attribute('width').exec(root)?.[1]);
	const height = length(attribute('height').exec(root)?.[1]);
	const viewBox = attribute('viewBox')
		.exec(root)?.[1]
		.slice(1, -1)
		.trim()
		.split(/[\s,]+/)
		.map(Number);
	const box = viewBox?.length === 4 && viewBox[2] > 0 && viewBox[3] > 0 ? viewBox : null;
	const own = width > 0 && height > 0;
	const size = targetSize(box ? box[2] : width, box ? box[3] : height, true);

	let tag = root.replace(new RegExp(attribute('width'), 'g'), '').replace(new RegExp(attribute('height'), 'g'), '');
	// Without a viewBox the drawing would keep its size instead of scaling with the new one
	const added = !box && own ? ` viewBox="0 0 ${width} ${height}"` : '';
	tag = `${tag.slice(0, 4)} width="${size.width}" height="${size.height}"${added}${tag.slice(4)}`;
	return svg.slice(0, start) + tag + svg.slice(start + root.length);
}

/** For files the system gives no type, for example .ico on some */
const TYPES: Record<string, string> = {
	gif: 'image/gif',
	ico: 'image/x-icon',
	jpeg: 'image/jpeg',
	jpg: 'image/jpeg',
	png: 'image/png',
	svg: 'image/svg+xml',
	webp: 'image/webp'
};

/**
 * The blob as a data URL with an image type: its own, else the one of the file extension. Without
 * either it says PNG; browsers recognize raster images by their content anyway.
 */
export function dataUrl(source: Blob): Promise<string> {
	const extension = source instanceof File ? source.name.split('.').pop()!.toLowerCase() : '';
	const type = source.type.startsWith('image/') ? source.type : (TYPES[extension] ?? 'image/png');
	return new Promise((resolve, reject) => {
		const reader = new FileReader();
		reader.onload = () => resolve(reader.result as string);
		reader.onerror = () => reject(new LogoImageError('unreadable'));
		reader.readAsDataURL(source.slice(0, source.size, type));
	});
}

function loadImage(url: string): Promise<HTMLImageElement> {
	return new Promise((resolve, reject) => {
		const image = new Image();
		image.onload = () => resolve(image);
		image.onerror = () => reject(new LogoImageError('unreadable'));
		image.src = url;
	});
}

/** A PNG of at most 256×256 pixels made from the given image; rejects with LogoImageError. */
export async function toLogoPng(source: Blob): Promise<Blob> {
	if (source.size > MAX_SOURCE_BYTES) throw new LogoImageError('tooLarge');
	const name = source instanceof File ? source.name : '';
	const vector = source.type === 'image/svg+xml' || /\.svg$/i.test(name);
	const input = vector ? new Blob([sizedSvg(await source.text())], { type: 'image/svg+xml' }) : source;
	try {
		const image = await loadImage(await dataUrl(input));
		if (!vector && !(image.naturalWidth && image.naturalHeight)) throw new LogoImageError('unreadable');
		const size = targetSize(image.naturalWidth, image.naturalHeight, vector);
		const canvas = document.createElement('canvas');
		canvas.width = size.width;
		canvas.height = size.height;
		const context = canvas.getContext('2d');
		if (!context) throw new LogoImageError('unreadable');
		context.imageSmoothingQuality = 'high';
		context.drawImage(image, 0, 0, size.width, size.height);
		return await new Promise<Blob>((resolve, reject) => {
			canvas.toBlob((png) => (png ? resolve(png) : reject(new LogoImageError('unreadable'))), 'image/png');
		});
	} catch (e) {
		// For example a canvas the browser refuses to export
		throw e instanceof LogoImageError ? e : new LogoImageError('unreadable');
	}
}
