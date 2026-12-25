import { afterEach, describe, expect, it, vi } from 'vitest';
import { dataUrl, LogoImageError, MAX_SOURCE_BYTES, sizedSvg, targetSize, toLogoPng } from '#lib/payees/logoImage.ts';

describe('targetSize', () => {
	it.each([
		[600, 300, false, 256, 128],
		[300, 600, false, 128, 256],
		[20, 10, false, 20, 10],
		[20, 10, true, 256, 128],
		[5000, 1, false, 256, 1],
		[0, 0, true, 256, 256],
		[NaN, 10, false, 256, 256]
	])('%i × %i (vector: %s) becomes %i × %i', (width, height, vector, w, h) => {
		expect(targetSize(width, height, vector)).toEqual({ width: w, height: h });
	});
});

describe('sizedSvg', () => {
	it('handles hostile prologs in linear time', () => {
		for (const hostile of [
			'<!doctype[' + ']['.repeat(100_000),
			'<!doctype a>'.repeat(100_000),
			'<!---->'.repeat(100_000),
			'<?'.repeat(100_000)
		]) {
			const start = performance.now();
			expect(sizedSvg(hostile)).toBe(hostile);
			expect(performance.now() - start).toBeLessThan(2000);
		}
	});

	it('sizes the root from the viewBox', () => {
		expect(sizedSvg('<svg viewBox="0 0 20 10"><rect width="5"/></svg>')).toBe(
			'<svg width="256" height="128" viewBox="0 0 20 10"><rect width="5"/></svg>'
		);
		expect(sizedSvg("<svg width='100%' height='100%' viewBox='0,0,10,10'/>")).toBe('<svg width="256" height="256" viewBox=\'0,0,10,10\'/>');
	});

	it('adds a viewBox so that a sized drawing scales', () => {
		expect(sizedSvg('<svg width="32px" height="16px"></svg>')).toBe('<svg width="256" height="128" viewBox="0 0 32 16"></svg>');
	});

	it('uses a square without any size', () => {
		expect(sizedSvg('<svg xmlns="x"></svg>')).toBe('<svg width="256" height="256" xmlns="x"></svg>');
	});

	it('skips the prolog and leaves other texts alone', () => {
		const prolog = '\ufeff<?xml version="1.0"?>\n<!-- <svg> --><!DOCTYPE svg [<!ENTITY a "b">]>\n';
		expect(sizedSvg(`${prolog}<svg data-a=">"/>`)).toBe(`${prolog}<svg width="256" height="256" data-a=">"/>`);
		expect(sizedSvg('<html><svg/></html>')).toBe('<html><svg/></html>');
		expect(sizedSvg('not an image')).toBe('not an image');
	});
});

describe('dataUrl', () => {
	// Node has no FileReader
	class Reader {
		result = '';
		onload = () => {};
		readAsDataURL(blob: Blob) {
			void blob.arrayBuffer().then((bytes) => {
				this.result = `data:${blob.type};base64,${Buffer.from(bytes).toString('base64')}`;
				this.onload();
			});
		}
	}
	afterEach(() => {
		vi.unstubAllGlobals();
	});

	it.each([
		['logo.bin', 'image/webp', 'image/webp'],
		['logo.ICO', '', 'image/x-icon'],
		['logo.svg', 'application/octet-stream', 'image/svg+xml'],
		['logo', '', 'image/png']
	])('gives %s of type "%s" the type %s', async (name, type, expected) => {
		vi.stubGlobal('FileReader', Reader);
		await expect(dataUrl(new File(['abc'], name, { type }))).resolves.toBe(`data:${expected};base64,YWJj`);
	});
});

describe('toLogoPng', () => {
	it('refuses large files before decoding them', async () => {
		const large = new Blob([new Uint8Array(MAX_SOURCE_BYTES + 1)]);
		await expect(toLogoPng(large)).rejects.toEqual(new LogoImageError('tooLarge'));
	});
});
