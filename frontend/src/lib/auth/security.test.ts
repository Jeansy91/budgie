import { afterEach, describe, expect, it, vi } from 'vitest';
import { copyText, groupSecret, platformName } from '#lib/auth/security.ts';

afterEach(() => vi.unstubAllGlobals());

describe('groupSecret', () => {
	it('groups in fours without a trailing space', () => {
		expect(groupSecret('ABCDEFGHIJ')).toBe('ABCD EFGH IJ');
		expect(groupSecret('ABCD EFGH')).toBe('ABCD EFGH');
		expect(groupSecret('')).toBe('');
	});
});

describe('copyText', () => {
	it('writes to the clipboard', async () => {
		const writeText = vi.fn().mockResolvedValue(undefined);
		vi.stubGlobal('navigator', { clipboard: { writeText } });
		await expect(copyText('abc')).resolves.toBe(true);
		expect(writeText).toHaveBeenCalledWith('abc');
	});

	it('returns false without a clipboard or when writing fails', async () => {
		vi.stubGlobal('navigator', {});
		await expect(copyText('abc')).resolves.toBe(false);
		vi.stubGlobal('navigator', { clipboard: { writeText: () => Promise.reject(new Error('denied')) } });
		await expect(copyText('abc')).resolves.toBe(false);
	});
});

describe('platformName', () => {
	it.each([
		['Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)', 'iPhone'],
		['Mozilla/5.0 (iPad; CPU OS 18_0 like Mac OS X)', 'iPad'],
		['Mozilla/5.0 (Linux; Android 15; Pixel 9)', 'Android'],
		['Mozilla/5.0 (X11; CrOS x86_64 1)', 'Chromebook'],
		['Mozilla/5.0 (Windows NT 10.0; Win64; x64)', 'Windows'],
		['Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)', 'Mac'],
		['Mozilla/5.0 (X11; Linux x86_64)', 'Linux'],
		['something else', 'Passkey']
	])('%s -> %s', (agent, name) => {
		expect(platformName(agent)).toBe(name);
	});
});
