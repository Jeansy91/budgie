import { afterEach, describe, expect, it, vi } from 'vitest';
import {
	PasskeyError,
	authenticationToJSON,
	createPasskey,
	creationOptions,
	fromBase64url,
	getPasskey,
	passkeyProblem,
	passkeysSupported,
	registrationToJSON,
	requestOptions,
	toBase64url
} from '#lib/auth/webauthn.ts';
import de from '#lib/i18n/de.ts';

const bytes = (...values: number[]) => new Uint8Array(values).buffer;
const b64 = (...values: number[]) => toBase64url(bytes(...values));

const creation: PublicKeyCredentialCreationOptionsJSON = {
	challenge: b64(1, 2, 3),
	rp: { id: 'budgie.test', name: 'Budgie' },
	user: { id: b64(4), name: 'anna', displayName: 'Anna' },
	pubKeyCredParams: [{ type: 'public-key', alg: -7 }],
	excludeCredentials: [{ id: b64(5), type: 'public-key' }]
};

const registration = (extra: object = {}, response: object = {}) =>
	({
		id: 'abc',
		rawId: bytes(251, 255),
		type: 'public-key',
		authenticatorAttachment: 'platform',
		getClientExtensionResults: () => ({ credProps: { rk: true } }),
		response: { clientDataJSON: bytes(1), attestationObject: bytes(2), getTransports: () => ['internal'], ...response },
		...extra
	}) as unknown as PublicKeyCredential;

const assertion = (userHandle: ArrayBuffer | null) =>
	({
		id: 'abc',
		rawId: bytes(9),
		type: 'public-key',
		authenticatorAttachment: null,
		getClientExtensionResults: () => ({}),
		response: { clientDataJSON: bytes(1), authenticatorData: bytes(2), signature: bytes(3), userHandle }
	}) as unknown as PublicKeyCredential;

afterEach(() => vi.unstubAllGlobals());

describe('options', () => {
	it('decodes the binary fields of creation options', () => {
		const options = creationOptions(creation);
		expect([...(options.challenge as Uint8Array)]).toEqual([1, 2, 3]);
		expect([...(options.user.id as Uint8Array)]).toEqual([4]);
		expect([...(options.excludeCredentials![0].id as Uint8Array)]).toEqual([5]);
		expect(options.rp.id).toBe('budgie.test');
	});

	it('decodes request options with and without allowed credentials', () => {
		expect(requestOptions({ challenge: b64(7) }).allowCredentials).toBeUndefined();
		const options = requestOptions({ challenge: b64(7), allowCredentials: [{ id: b64(8), type: 'public-key' }] });
		expect([...(options.allowCredentials![0].id as Uint8Array)]).toEqual([8]);
	});
});

describe('credential to JSON', () => {
	it('encodes a registration', () => {
		expect(registrationToJSON(registration())).toEqual({
			id: 'abc',
			rawId: '-_8',
			type: 'public-key',
			authenticatorAttachment: 'platform',
			clientExtensionResults: { credProps: { rk: true } },
			response: { clientDataJSON: b64(1), attestationObject: b64(2), transports: ['internal'] }
		});
		expect([...fromBase64url('-_8')]).toEqual([251, 255]);
	});

	it('copes with missing optional methods', () => {
		const json = registrationToJSON(
			registration({ getClientExtensionResults: undefined, authenticatorAttachment: undefined }, { getTransports: undefined })
		);
		expect(json.response.transports).toEqual([]);
		expect(json.clientExtensionResults).toEqual({});
		expect(json.authenticatorAttachment).toBeUndefined();
	});

	it('encodes an assertion with and without user handle', () => {
		expect(authenticationToJSON(assertion(bytes(4))).response).toEqual({
			clientDataJSON: b64(1),
			authenticatorData: b64(2),
			signature: b64(3),
			userHandle: b64(4)
		});
		expect(authenticationToJSON(assertion(null)).response.userHandle).toBeUndefined();
	});
});

describe('passkeysSupported', () => {
	it('needs a secure context, PublicKeyCredential and the credentials API', () => {
		expect(passkeysSupported()).toBe(false);
		vi.stubGlobal('window', { isSecureContext: false, PublicKeyCredential: function () {} });
		vi.stubGlobal('navigator', { credentials: {} });
		expect(passkeysSupported()).toBe(false);
		vi.stubGlobal('window', { isSecureContext: true, PublicKeyCredential: function () {} });
		expect(passkeysSupported()).toBe(true);
		vi.stubGlobal('navigator', {});
		expect(passkeysSupported()).toBe(false);
	});
});

describe('ceremonies', () => {
	const failure = (p: Promise<unknown>) =>
		p.then(
			() => {
				throw new Error('expected a failure');
			},
			(e: PasskeyError) => e
		);

	it.each([
		['NotAllowedError', 'cancelled'],
		['AbortError', 'cancelled'],
		['InvalidStateError', 'registered'],
		['SecurityError', 'address'],
		['UnknownError', 'other']
	] as const)('reports %s as %s', async (name, kind) => {
		vi.stubGlobal('navigator', { credentials: { create: () => Promise.reject(new DOMException('x', name)) } });
		const error = await failure(createPasskey(creation));
		expect(error).toBeInstanceOf(PasskeyError);
		expect(error.kind).toBe(kind);
		expect(error.message).toBe(de.passkeyError[kind]);
	});

	it('treats no credential as cancelled', async () => {
		vi.stubGlobal('navigator', { credentials: { get: () => Promise.resolve(null) } });
		expect((await failure(getPasskey({ challenge: b64(1) }))).kind).toBe('cancelled');
		expect(passkeyProblem(null)).toBe('other');
	});

	it('returns the JSON form', async () => {
		vi.stubGlobal('navigator', {
			credentials: { create: () => Promise.resolve(registration()), get: () => Promise.resolve(assertion(null)) }
		});
		await expect(createPasskey(creation)).resolves.toMatchObject({ id: 'abc' });
		await expect(getPasskey({ challenge: b64(1) })).resolves.toMatchObject({ rawId: b64(9) });
	});
});
