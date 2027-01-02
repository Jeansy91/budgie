import * as fc from 'fast-check';
import { describe, expect, it } from 'vitest';
import { fromBase64url, toBase64url } from '#lib/auth/webauthn.ts';

describe('base64url', () => {
	it('round-trips any bytes without padding or unsafe characters', () => {
		fc.assert(
			fc.property(fc.uint8Array({ maxLength: 500 }), (bytes) => {
				const text = toBase64url(bytes);
				expect(text).toMatch(/^[A-Za-z0-9_-]*$/);
				expect([...fromBase64url(text)]).toEqual([...bytes]);
				expect(toBase64url(bytes.slice().buffer)).toBe(text);
			})
		);
	});
});
