import { api } from '#lib/api.ts';
import { UNCATEGORIZED_FILTER, UNSURE_FILTER, orderSuggestionCount, reviewTotal } from '#lib/transactions/reviewCounts.ts';
import type { MerchantAccount } from '#lib/types.ts';

/** Counters shown as badges in the navigation; 0 = hidden. */
export const navCounts = $state({ review: 0 });

let latest = 0;

/** Same endpoint as the lists of the review page, so badge and lists agree (visible accounts only). */
const total = (filter: Record<string, unknown>) =>
	api<{ total: number }>('/transactions', { params: { ...filter, limit: 1 } }).then((r) => r.total);

/** Reload the counters. Fails silently: a stale badge is better than an error banner. */
export async function loadNavCounts(): Promise<void> {
	const mine = ++latest;
	try {
		const [unsure, uncategorized, merchants] = await Promise.all([
			total(UNSURE_FILTER),
			total(UNCATEGORIZED_FILTER),
			api<MerchantAccount[]>('/merchants')
		]);
		if (mine === latest) navCounts.review = reviewTotal({ unsure, uncategorized, orders: orderSuggestionCount(merchants) });
	} catch {
		// keep the previous value
	}
}
