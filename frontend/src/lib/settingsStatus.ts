import type { Account, AiStatus, BudgetSettings, CsvProfile, MerchantAccount, TransferSettings, User } from './types';

/** Translation function as passed in by the caller (keeps this module free of the i18n runtime). */
export type Translate = (key: string, params?: Record<string, string | number>) => string;

/** Short status of a settings tile: one or two lines plus an optional highlighted badge. */
export interface TileStatus {
	lines: string[];
	/** Something that needs attention, shown as an amber pill */
	badge?: string;
}

/** True when `pathname` is `base` or below it (segment-aware: /settings/account does not match /settings/accounts). */
export function isUnder(pathname: string, base: string): boolean {
	if (base === '/') return pathname === '/';
	return pathname === base || pathname.startsWith(base + '/');
}

/** Open merchant suggestions over all merchant accounts (badge of "Amazon and PayPal"). */
export function sumSuggestions(merchants: Pick<MerchantAccount, 'suggested_count'>[]): number {
	return merchants.reduce((sum, m) => sum + m.suggested_count, 0);
}

/** Transactions the AI assigned or suggested that nobody confirmed yet; 0 while the AI is off. */
export function aiReviewCount(ai: Pick<AiStatus, 'enabled' | 'ai_categorized' | 'suggestions'> | null): number {
	return ai?.enabled ? ai.ai_categorized + ai.suggestions : 0;
}

export function bankCount(accounts: Pick<Account, 'bank'>[]): number {
	return new Set(accounts.map((a) => a.bank)).size;
}

export function accountsStatus(accounts: Account[], tr: Translate): TileStatus {
	if (!accounts.length) return { lines: [tr('settings.hub.noAccounts')] };
	return {
		lines: [`${tr('settings.accountCount', { count: accounts.length })} · ${tr('settings.bankCount', { count: bankCount(accounts) })}`]
	};
}

export function transfersStatus(s: TransferSettings, tr: Translate): TileStatus {
	return {
		lines: [s.auto_detect ? tr('settings.hub.detectionOn', { count: s.detected_count }) : tr('settings.hub.detectionOff')]
	};
}

export function merchantsStatus(merchants: MerchantAccount[], tr: Translate): TileStatus {
	if (!merchants.length) return { lines: [tr('settings.hub.merchantsNone')] };
	const open = sumSuggestions(merchants);
	return {
		lines: [tr('settings.hub.merchantsLinked', { count: merchants.length })],
		badge: open ? tr('merchants.stats.suggested', { count: open }) : undefined
	};
}

export function budgetStatus(s: BudgetSettings, tr: Translate): TileStatus {
	return {
		lines: [s.salary_shift_enabled ? tr('settings.hub.salaryShift', { count: s.salary_shift_days }) : tr('settings.hub.salaryShiftOff')]
	};
}

export function aiStatus(ai: AiStatus, formatPercent: (v: number) => string, tr: Translate): TileStatus {
	if (!ai.enabled) return { lines: [tr('ai.disabled')] };
	const review = aiReviewCount(ai);
	return {
		lines: [
			ai.model?.accuracy != null
				? tr('settings.hub.aiAccuracy', { value: formatPercent(ai.model.accuracy) })
				: tr('settings.hub.aiUntrained')
		],
		badge: review ? tr('settings.hub.toReview', { count: review }) : undefined
	};
}

export function csvStatus(profiles: CsvProfile[], tr: Translate): TileStatus {
	return { lines: [profiles.length ? tr('settings.hub.csvCount', { count: profiles.length }) : tr('settings.hub.csvNone')] };
}

export function usersStatus(users: User[], tr: Translate): TileStatus {
	const admins = users.filter((u) => u.is_admin).length;
	return { lines: [`${tr('settings.hub.userCount', { count: users.length })} · ${tr('settings.hub.adminCount', { count: admins })}`] };
}

/** `current` is the stored preference (null/auto = follow the browser); `labels` maps language codes to names. */
export function languageStatus(
	current: string | null | undefined,
	labels: Record<string, string>,
	browser: string,
	tr: Translate
): TileStatus {
	const language = current && labels[current] ? labels[current] : `${tr('settings.languageAuto')} (${labels[browser] ?? browser})`;
	return { lines: [tr('settings.hub.language', { language })] };
}
