import { api } from './api';
import { aiReviewCount, sumSuggestions } from './settingsStatus';
import type { AiStatus, MerchantAccount } from './types';

/** Counters shown as badges in the sidebar; 0 = hidden. */
export const navCounts = $state({ uncategorized: 0, merchants: 0, ai: 0 });

/** Reload the counters. Fails silently: a missing badge is better than an error banner. */
export async function loadNavCounts(): Promise<void> {
	const [ai, merchants] = await Promise.allSettled([api<AiStatus>('/ai/status'), api<MerchantAccount[]>('/merchants')]);
	if (ai.status === 'fulfilled') {
		navCounts.uncategorized = ai.value.uncategorized;
		navCounts.ai = aiReviewCount(ai.value);
	}
	if (merchants.status === 'fulfilled') navCounts.merchants = sumSuggestions(merchants.value);
}
