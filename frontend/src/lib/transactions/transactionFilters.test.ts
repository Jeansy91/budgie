import { describe, expect, it } from 'vitest';
import { netSum, parseDirection, parseMonth } from '#lib/transactions/transactionFilters.ts';

const month = (query: string) => parseMonth(new URLSearchParams(query), '2026-12');

describe('parseMonth', () => {
	it('starts with the current month when the URL has no parameters', () => {
		expect(month('')).toBe('2026-12');
	});

	it('takes a valid month from the URL', () => {
		expect(month('month=2026-01')).toBe('2026-01');
		expect(month('month=2025-12&category_id=3')).toBe('2025-12');
	});

	it('shows all months for month=all', () => {
		expect(month('month=all')).toBe('');
	});

	it('shows all months for links with other parameters but no month', () => {
		expect(month('account_id=1')).toBe('');
		expect(month('q=rewe')).toBe('');
	});

	it('treats invalid values as all months', () => {
		for (const value of ['', '2026', '2026-00', '2026-13', '2026-1', '2026-01-01', 'x2026-01', 'ALL']) {
			expect(month(`month=${value}`), value).toBe('');
		}
	});
});

describe('parseDirection', () => {
	it('accepts in and out, ignores everything else', () => {
		const direction = (query: string) => parseDirection(new URLSearchParams(query));
		expect(direction('direction=in')).toBe('in');
		expect(direction('direction=out')).toBe('out');
		expect(direction('direction=both')).toBe('');
		expect(direction('')).toBe('');
	});
});

describe('netSum', () => {
	it('adds money in and money out without rounding noise', () => {
		expect(netSum('0.30', '-0.10')).toBe(0.2);
		expect(netSum('100.00', '-250.50')).toBe(-150.5);
	});

	it('never returns negative zero', () => {
		expect(Object.is(netSum('0', '-0.000001'), 0)).toBe(true);
	});
});
