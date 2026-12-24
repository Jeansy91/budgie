/**
 * What waits for a decision, shared by the "to review" page and the nav badge.
 * The three parts do not overlap: a booking with a suggested order is asked about the order first,
 * and one with a category suggestion belongs to "AI is unsure", not to "without category".
 */
import type { MerchantAccount } from '#lib/types.ts';

/** GET /transactions filter of "AI is unsure": AI assignments and suggestions nobody confirmed. */
export const UNSURE_FILTER = { ai_review: true, no_order_suggestion: true } as const;

/** GET /transactions filter of "without category": nothing assigned and nothing suggested. */
export const UNCATEGORIZED_FILTER = { uncategorized: true, no_suggestion: true, no_order_suggestion: true } as const;

/** Open order suggestions over all merchant accounts (the API counts only visible accounts). */
export function orderSuggestionCount(merchants: Pick<MerchantAccount, 'suggested_count'>[]): number {
	return merchants.reduce((sum, m) => sum + m.suggested_count, 0);
}

export function reviewTotal(parts: { unsure: number; orders: number; uncategorized: number }): number {
	return parts.unsure + parts.orders + parts.uncategorized;
}
