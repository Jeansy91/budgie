import { describe, expect, it } from 'vitest';
import { isSyncActive, syncStepIndex } from '#lib/accounts/bank/syncStep.ts';

describe('syncStepIndex', () => {
	it('starts with the PIN form while there is no job', () => {
		expect(syncStepIndex(null)).toBe(0);
	});

	it('is in the approval phase while the job is running or waits for the user', () => {
		for (const state of ['running', 'need_choice', 'need_tan'] as const) expect(syncStepIndex({ state })).toBe(1);
	});

	it('shows the result once the job has ended, however it ended', () => {
		for (const state of ['done', 'error', 'cancelled'] as const) expect(syncStepIndex({ state })).toBe(2);
	});
});

describe('isSyncActive', () => {
	it('is true only for unfinished jobs', () => {
		expect(isSyncActive(null)).toBe(false);
		expect(isSyncActive({ state: 'need_tan' })).toBe(true);
		expect(isSyncActive({ state: 'done' })).toBe(false);
		expect(isSyncActive({ state: 'error' })).toBe(false);
	});
});
