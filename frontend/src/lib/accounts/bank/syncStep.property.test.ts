import * as fc from 'fast-check';
import { describe, it } from 'vitest';
import { SYNC_STEPS, isSyncActive, syncStepIndex } from '#lib/accounts/bank/syncStep.ts';

const state = fc.constantFrom('running', 'need_choice', 'need_tan', 'done', 'error', 'cancelled' as const);
const job = fc.option(fc.record({ state }), { nil: null });

describe('syncStep (properties)', () => {
	it('step index is always a valid index into SYNC_STEPS and matches activity', () => {
		fc.assert(
			fc.property(job, (j) => {
				const i = syncStepIndex(j);
				return i >= 0 && i < SYNC_STEPS.length && (j === null ? i === 0 : i === (isSyncActive(j) ? 1 : 2));
			})
		);
	});
});
