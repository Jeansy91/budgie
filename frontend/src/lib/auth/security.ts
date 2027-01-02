/** Small helpers for the dialogs around two-factor sign-in and passkeys. */

/** The TOTP secret in groups of four, so it can be typed by hand. */
export const groupSecret = (secret: string) => secret.replace(/\s+/g, '').replace(/(.{4})(?=.)/g, '$1 ');

/** False where the clipboard is not available (no HTTPS) or refuses. */
export async function copyText(text: string): Promise<boolean> {
	try {
		if (!navigator.clipboard) return false;
		await navigator.clipboard.writeText(text);
		return true;
	} catch {
		return false;
	}
}

const PLATFORMS: [RegExp, string][] = [
	[/iPhone/, 'iPhone'],
	[/iPad/, 'iPad'],
	[/Android/, 'Android'],
	[/CrOS/, 'Chromebook'],
	[/Windows/, 'Windows'],
	[/Macintosh|Mac OS X/, 'Mac'],
	[/Linux/, 'Linux']
];

/** Suggested name for a new passkey, from the user agent. */
export const platformName = (userAgent: string) => PLATFORMS.find(([pattern]) => pattern.test(userAgent))?.[1] ?? 'Passkey';
