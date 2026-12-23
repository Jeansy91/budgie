/** True when `pathname` is `base` or below it (segment-aware: /settings/account does not match /settings/accounts). */
export function isUnder(pathname: string, base: string): boolean {
	if (base === '/') return pathname === '/';
	return pathname === base || pathname.startsWith(base + '/');
}
