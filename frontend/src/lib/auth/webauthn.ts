/**
 * Passkeys: turns the JSON options of the server into what navigator.credentials
 * needs, and the credential back into its JSON form (WebAuthn L3). Done by hand
 * because parse…OptionsFromJSON and toJSON are missing in some browsers and
 * password managers.
 */
import { t } from '#lib/i18n/index.svelte.ts';

export interface RegistrationCredentialJSON {
	id: string;
	rawId: string;
	type: string;
	authenticatorAttachment?: string;
	clientExtensionResults: AuthenticationExtensionsClientOutputs;
	response: { clientDataJSON: string; attestationObject: string; transports: string[] };
}

export interface AuthenticationCredentialJSON {
	id: string;
	rawId: string;
	type: string;
	authenticatorAttachment?: string;
	clientExtensionResults: AuthenticationExtensionsClientOutputs;
	response: { clientDataJSON: string; authenticatorData: string; signature: string; userHandle?: string };
}

export function toBase64url(data: ArrayBuffer | Uint8Array): string {
	let binary = '';
	for (const byte of new Uint8Array(data)) binary += String.fromCharCode(byte);
	return btoa(binary).replaceAll('+', '-').replaceAll('/', '_').replaceAll('=', '');
}

export function fromBase64url(text: string): Uint8Array<ArrayBuffer> {
	const binary = atob(text.replaceAll('-', '+').replaceAll('_', '/'));
	return Uint8Array.from(binary, (c) => c.charCodeAt(0));
}

const descriptors = (list: PublicKeyCredentialDescriptorJSON[] | undefined) =>
	list?.map((d) => ({ ...d, id: fromBase64url(d.id) }) as PublicKeyCredentialDescriptor);

export function creationOptions(json: PublicKeyCredentialCreationOptionsJSON): PublicKeyCredentialCreationOptions {
	return {
		...json,
		challenge: fromBase64url(json.challenge),
		user: { ...json.user, id: fromBase64url(json.user.id) },
		excludeCredentials: descriptors(json.excludeCredentials)
	} as PublicKeyCredentialCreationOptions;
}

export function requestOptions(json: PublicKeyCredentialRequestOptionsJSON): PublicKeyCredentialRequestOptions {
	return {
		...json,
		challenge: fromBase64url(json.challenge),
		allowCredentials: descriptors(json.allowCredentials)
	} as PublicKeyCredentialRequestOptions;
}

function common(credential: PublicKeyCredential) {
	return {
		id: credential.id,
		rawId: toBase64url(credential.rawId),
		type: credential.type,
		authenticatorAttachment: credential.authenticatorAttachment ?? undefined,
		clientExtensionResults: credential.getClientExtensionResults?.() ?? {}
	};
}

export function registrationToJSON(credential: PublicKeyCredential): RegistrationCredentialJSON {
	const response = credential.response as AuthenticatorAttestationResponse;
	return {
		...common(credential),
		response: {
			clientDataJSON: toBase64url(response.clientDataJSON),
			attestationObject: toBase64url(response.attestationObject),
			transports: response.getTransports?.() ?? []
		}
	};
}

export function authenticationToJSON(credential: PublicKeyCredential): AuthenticationCredentialJSON {
	const response = credential.response as AuthenticatorAssertionResponse;
	return {
		...common(credential),
		response: {
			clientDataJSON: toBase64url(response.clientDataJSON),
			authenticatorData: toBase64url(response.authenticatorData),
			signature: toBase64url(response.signature),
			userHandle: response.userHandle ? toBase64url(response.userHandle) : undefined
		}
	};
}

/** Passkeys need HTTPS (or localhost) and a browser that knows them. */
export function passkeysSupported(): boolean {
	return (
		typeof window !== 'undefined' &&
		window.isSecureContext &&
		typeof window.PublicKeyCredential === 'function' &&
		Boolean(navigator.credentials)
	);
}

export type PasskeyProblem = 'cancelled' | 'registered' | 'address' | 'other';

/** A failure of the browser dialog, with a translated message. */
export class PasskeyError extends Error {
	constructor(public kind: PasskeyProblem) {
		super(t(`passkeyError.${kind}`));
	}
}

const PROBLEMS: Record<string, PasskeyProblem> = {
	NotAllowedError: 'cancelled',
	AbortError: 'cancelled',
	InvalidStateError: 'registered',
	SecurityError: 'address'
};

export const passkeyProblem = (error: unknown): PasskeyProblem => PROBLEMS[(error as Error | null)?.name ?? ''] ?? 'other';

async function ceremony<T>(run: () => Promise<Credential | null>, convert: (c: PublicKeyCredential) => T): Promise<T> {
	try {
		const credential = await run();
		if (!credential) throw new PasskeyError('cancelled');
		return convert(credential as PublicKeyCredential);
	} catch (e) {
		throw e instanceof PasskeyError ? e : new PasskeyError(passkeyProblem(e));
	}
}

export const createPasskey = (json: PublicKeyCredentialCreationOptionsJSON) =>
	ceremony(() => navigator.credentials.create({ publicKey: creationOptions(json) }), registrationToJSON);

export const getPasskey = (json: PublicKeyCredentialRequestOptionsJSON) =>
	ceremony(() => navigator.credentials.get({ publicKey: requestOptions(json) }), authenticationToJSON);
