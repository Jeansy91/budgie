import * as fc from 'fast-check';
import { describe, it } from 'vitest';
import { summarizeSync } from '#lib/accounts/bank/syncSummary.ts';
import type { SyncResult } from '#lib/types.ts';

const result: fc.Arbitrary<SyncResult> = fc.record({
	iban: fc.string(),
	account_id: fc.option(fc.nat(), { nil: null }),
	account_name: fc.option(fc.string(), { nil: null }),
	account_created: fc.boolean(),
	since: fc.option(fc.constantFrom('2026-01-01', '2026-02-01', '2026-03-01'), { nil: null }),
	rows_total: fc.nat(1000),
	rows_imported: fc.nat(1000),
	rows_duplicate: fc.nat(1000),
	rows_categorized: fc.nat(1000),
	skipped: fc.option(fc.string({ minLength: 1 }), { nil: null })
});
const results = fc.array(result, { maxLength: 30 });

describe('summarizeSync (properties)', () => {
	it('partitions all results exactly once', () => {
		fc.assert(
			fc.property(results, (rs) => {
				const s = summarizeSync(rs);
				return (
					s.withNew.length + s.withoutNew.length + s.skipped.length === rs.length && s.accounts === s.withNew.length + s.withoutNew.length
				);
			})
		);
	});

	it('totals equal the sum over synced accounts and ignore skipped ones', () => {
		fc.assert(
			fc.property(results, (rs) => {
				const s = summarizeSync(rs);
				const synced = rs.filter((r) => !r.skipped);
				const total = (k: 'rows_imported' | 'rows_categorized' | 'rows_duplicate') => synced.reduce((n, r) => n + r[k], 0);
				return (
					s.imported === total('rows_imported') && s.categorized === total('rows_categorized') && s.duplicates === total('rows_duplicate')
				);
			})
		);
	});

	it('since is only set when all synced accounts share it, and order does not change totals', () => {
		fc.assert(
			fc.property(results, (rs) => {
				const s = summarizeSync(rs);
				const r = summarizeSync([...rs].reverse());
				const sinces = new Set(rs.filter((x) => !x.skipped).map((x) => x.since));
				const sinceOk = s.since === (sinces.size === 1 ? [...sinces][0] : null);
				return sinceOk && r.imported === s.imported && r.accounts === s.accounts && r.since === s.since;
			})
		);
	});
});
