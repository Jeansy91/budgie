import * as fc from 'fast-check';
import { describe, it } from 'vitest';
import { syncProgress } from '#lib/accounts/bank/syncProgress.ts';

const job = (progress_done: number, progress_total: number) => ({ progress_done, progress_total });
const count = fc.integer({ min: -1000, max: 100000 });

describe('syncProgress (properties)', () => {
	it('percent is an integer within 0-100 and done never exceeds total', () => {
		fc.assert(
			fc.property(count, count, (done, total) => {
				const p = syncProgress(job(done, total));
				if (total <= 0) return p.account === null && p.percent === null;
				return (
					p.percent !== null &&
					Number.isInteger(p.percent) &&
					p.percent >= 0 &&
					p.percent <= 100 &&
					p.account !== null &&
					p.account.total === total &&
					p.account.done >= 1 &&
					p.account.done <= total
				);
			})
		);
	});

	it('never throws for arbitrary doubles including NaN and Infinity', () => {
		fc.assert(fc.property(fc.double(), fc.double(), (done, total) => typeof syncProgress(job(done, total)) === 'object'));
	});

	it('percent is monotonic in done', () => {
		fc.assert(
			fc.property(fc.integer({ min: 1, max: 10000 }), fc.nat(20000), fc.nat(20000), (total, a, b) => {
				const [lo, hi] = a <= b ? [a, b] : [b, a];
				return (syncProgress(job(lo, total)).percent ?? 0) <= (syncProgress(job(hi, total)).percent ?? 0);
			})
		);
	});
});
