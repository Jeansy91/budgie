/** True when `pathname` is `base` or below it (segment-aware: /settings/account does not match /settings/accounts). */
export function isUnder(pathname: string, base: string): boolean {
	if (base === '/') return pathname === '/';
	return pathname === base || pathname.startsWith(base + '/');
}

/** Whether the navigation entry `href` is the current one; the overview includes its other tabs. */
export function isNavActive(pathname: string, href: string): boolean {
	return isUnder(pathname, href) || (href === '/' && ['/budgets', '/reports'].some((tab) => isUnder(pathname, tab)));
}
