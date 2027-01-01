import { describe, expect, it } from 'vitest';
import { isNavActive, isUnder } from '#lib/paths.ts';

describe('isUnder', () => {
	it('matches the path itself and children, not siblings with the same prefix', () => {
		expect(isUnder('/settings', '/settings')).toBe(true);
		expect(isUnder('/settings/accounts/3', '/settings/accounts')).toBe(true);
		expect(isUnder('/settings/accounts', '/settings/account')).toBe(false);
		expect(isUnder('/settings/account', '/settings/accounts')).toBe(false);
		expect(isUnder('/settingsx', '/settings')).toBe(false);
	});

	it('only matches the root exactly', () => {
		expect(isUnder('/', '/')).toBe(true);
		expect(isUnder('/transactions', '/')).toBe(false);
	});
});

describe('isNavActive', () => {
	it('keeps the overview entry active on its other tabs', () => {
		expect(isNavActive('/', '/')).toBe(true);
		expect(isNavActive('/budgets', '/')).toBe(true);
		expect(isNavActive('/reports', '/')).toBe(true);
		expect(isNavActive('/reports/year', '/')).toBe(true);
		expect(isNavActive('/transactions', '/')).toBe(false);
		expect(isNavActive('/budgets', '/categories')).toBe(false);
	});
});
