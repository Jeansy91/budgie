import { describe, expect, it } from 'vitest';
import {
	accountsStatus,
	aiReviewCount,
	aiStatus,
	bankCount,
	budgetStatus,
	csvStatus,
	isUnder,
	languageStatus,
	merchantsStatus,
	sumSuggestions,
	transfersStatus,
	usersStatus
} from './settingsStatus';
import type { Account, AiStatus, BudgetSettings, MerchantAccount, TransferSettings, User } from './types';

// Echoes key and parameters so the tests do not depend on the wording
const tr = (key: string, params: Record<string, string | number> = {}) =>
	[key, ...Object.entries(params).map(([k, v]) => `${k}=${v}`)].join(' ');

const acc = (id: number, bank: string) => ({ id, bank }) as Account;
const merchant = (suggested_count: number) => ({ suggested_count }) as MerchantAccount;
const ai = (patch: Partial<AiStatus>) => ({ enabled: true, ai_categorized: 0, suggestions: 0, model: null, ...patch }) as AiStatus;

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

describe('badge counts', () => {
	it('sums open merchant suggestions', () => {
		expect(sumSuggestions([])).toBe(0);
		expect(sumSuggestions([merchant(3), merchant(0), merchant(4)])).toBe(7);
	});

	it('counts AI assignments and suggestions, but nothing while the AI is off', () => {
		expect(aiReviewCount(null)).toBe(0);
		expect(aiReviewCount(ai({ ai_categorized: 20, suggestions: 10 }))).toBe(30);
		expect(aiReviewCount(ai({ enabled: false, ai_categorized: 20, suggestions: 10 }))).toBe(0);
	});
});

describe('tile status', () => {
	it('counts accounts and distinct banks', () => {
		const accounts = [acc(1, 'ING'), acc(2, 'ING'), acc(3, 'DKB')];
		expect(bankCount(accounts)).toBe(2);
		expect(accountsStatus(accounts, tr).lines).toEqual(['settings.accountCount count=3 · settings.bankCount count=2']);
		expect(accountsStatus([], tr).lines).toEqual(['settings.hub.noAccounts']);
	});

	it('reports transfer detection', () => {
		const s = { auto_detect: true, detected_count: 42 } as TransferSettings;
		expect(transfersStatus(s, tr).lines).toEqual(['settings.hub.detectionOn count=42']);
		expect(transfersStatus({ ...s, auto_detect: false }, tr).lines).toEqual(['settings.hub.detectionOff']);
	});

	it('shows merchants with an amber badge only when suggestions are open', () => {
		expect(merchantsStatus([merchant(3), merchant(4)], tr)).toEqual({
			lines: ['settings.hub.merchantsLinked count=2'],
			badge: 'merchants.stats.suggested count=7'
		});
		expect(merchantsStatus([merchant(0)], tr).badge).toBeUndefined();
		expect(merchantsStatus([], tr).lines).toEqual(['settings.hub.merchantsNone']);
	});

	it('reports the budget month shift', () => {
		const s = { salary_shift_enabled: true, salary_shift_days: 5 } as BudgetSettings;
		expect(budgetStatus(s, tr).lines).toEqual(['settings.hub.salaryShift count=5']);
		expect(budgetStatus({ ...s, salary_shift_enabled: false }, tr).lines).toEqual(['settings.hub.salaryShiftOff']);
	});

	it('reports AI accuracy and the review badge', () => {
		const model = { accuracy: 0.91 } as AiStatus['model'];
		const status = aiStatus(ai({ model, ai_categorized: 20, suggestions: 10 }), (v) => `${Math.round(v * 100)} %`, tr);
		expect(status).toEqual({ lines: ['settings.hub.aiAccuracy value=91 %'], badge: 'settings.hub.toReview count=30' });
		expect(aiStatus(ai({}), String, tr)).toEqual({ lines: ['settings.hub.aiUntrained'], badge: undefined });
		expect(aiStatus(ai({ enabled: false }), String, tr).lines).toEqual(['ai.disabled']);
	});

	it('counts CSV templates, users and admins', () => {
		expect(csvStatus([], tr).lines).toEqual(['settings.hub.csvNone']);
		expect(csvStatus([{ id: 1, name: 'x', created_at: '' }], tr).lines).toEqual(['settings.hub.csvCount count=1']);
		const users = [{ is_admin: true }, { is_admin: false }] as User[];
		expect(usersStatus(users, tr).lines).toEqual(['settings.hub.userCount count=2 · settings.hub.adminCount count=1']);
	});

	it('names the language, resolving "automatic" to the browser language', () => {
		const labels = { de: 'Deutsch', en: 'English' };
		expect(languageStatus('en', labels, 'de', tr).lines).toEqual(['settings.hub.language language=English']);
		expect(languageStatus(null, labels, 'de', tr).lines).toEqual(['settings.hub.language language=settings.languageAuto (Deutsch)']);
	});
});
