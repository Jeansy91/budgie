import type { SyncJob } from '#lib/types.ts';

export interface SyncProgress {
	/** Values for the "Account {done} of {total}" text, or null while the account list is unknown */
	account: { done: number; total: number } | null;
	/** 0-100, or null if the total is not known yet (indeterminate) */
	percent: number | null;
}

/** Title numbers and bar width of a running sync. `done` in the text is the account being fetched. */
export function syncProgress(job: Pick<SyncJob, 'progress_done' | 'progress_total'>): SyncProgress {
	const total = job.progress_total;
	if (!(total > 0)) return { account: null, percent: null };
	const done = Math.min(Math.max(job.progress_done, 0), total);
	return { account: { done: Math.min(done + 1, total), total }, percent: Math.round((done / total) * 100) };
}
