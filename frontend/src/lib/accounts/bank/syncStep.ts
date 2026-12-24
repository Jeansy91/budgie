import type { SyncJob } from '#lib/types.ts';

/** Steps of the sync dialog, in order */
export const SYNC_STEPS = ['pin', 'approval', 'result'] as const;
export type SyncStep = (typeof SYNC_STEPS)[number];

/** Whether the job still needs the dialog to stay open (it can only be left by cancelling) */
export function isSyncActive(job: Pick<SyncJob, 'state'> | null): boolean {
	return job !== null && (job.state === 'running' || job.state === 'need_tan' || job.state === 'need_choice');
}

/** Index into SYNC_STEPS: the PIN form before the start, the running/approval phase, then the outcome. */
export function syncStepIndex(job: Pick<SyncJob, 'state'> | null): number {
	if (!job) return 0;
	return isSyncActive(job) ? 1 : 2;
}
