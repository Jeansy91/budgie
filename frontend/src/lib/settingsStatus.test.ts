import { describe, expect, it } from 'vitest';
import { isUnder } from '#lib/settingsStatus.ts';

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
