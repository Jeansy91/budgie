import { describe, expect, it } from 'vitest';
import { UNCATEGORIZED_FILTER, UNSURE_FILTER, orderSuggestionCount, reviewTotal } from '#lib/transactions/reviewCounts.ts';

describe('review counts', () => {
	it('sums the order suggestions of all merchants', () => {
		expect(orderSuggestionCount([])).toBe(0);
		expect(orderSuggestionCount([{ suggested_count: 3 }, { suggested_count: 0 }, { suggested_count: 4 }])).toBe(7);
	});

	it('adds up the three sections', () => {
		expect(reviewTotal({ unsure: 30, orders: 7, uncategorized: 12 })).toBe(49);
		expect(reviewTotal({ unsure: 0, orders: 0, uncategorized: 0 })).toBe(0);
	});

	it('keeps the two transaction filters disjoint', () => {
		// "uncategorized" must leave the suggestions to the AI section, and both leave order suggestions to theirs
		expect(UNCATEGORIZED_FILTER.no_suggestion).toBe(true);
		expect(UNSURE_FILTER.no_order_suggestion).toBe(true);
		expect(UNCATEGORIZED_FILTER.no_order_suggestion).toBe(true);
	});
});
