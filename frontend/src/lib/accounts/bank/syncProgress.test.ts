import { describe, expect, it } from 'vitest';
import { syncProgress } from '#lib/accounts/bank/syncProgress.ts';

describe('syncProgress', () => {
	it('is indeterminate while the total is unknown', () => {
		expect(syncProgress({ progress_done: 0, progress_total: 0 })).toEqual({ account: null, percent: null });
	});

	it('shows the next account and the share already done', () => {
		expect(syncProgress({ progress_done: 2, progress_total: 5 })).toEqual({ account: { done: 3, total: 5 }, percent: 40 });
	});

	it('never exceeds the total', () => {
		expect(syncProgress({ progress_done: 5, progress_total: 5 })).toEqual({ account: { done: 5, total: 5 }, percent: 100 });
		expect(syncProgress({ progress_done: 9, progress_total: 5 }).percent).toBe(100);
	});
});
