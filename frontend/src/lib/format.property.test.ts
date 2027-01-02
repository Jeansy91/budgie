import * as fc from 'fast-check';
import { describe, it } from 'vitest';
import { day, fileSize, iban, money, monthLabel, number, percent, shiftMonth } from '#lib/format.ts';

const strip = (s: string) => s.replace(/\s+/g, '');

const month = fc.record({ y: fc.integer({ min: 1000, max: 9000 }), m: fc.integer({ min: 1, max: 12 }) });
const ym = ({ y, m }: { y: number; m: number }) => `${y}-${String(m).padStart(2, '0')}`;

describe('iban (properties)', () => {
	it('never throws, keeps all non-whitespace characters in order', () => {
		fc.assert(
			fc.property(fc.option(fc.string({ unit: 'binary' }), { nil: undefined }), (value) => strip(iban(value)) === strip(value ?? ''))
		);
	});

	it('groups by four with single spaces and is idempotent', () => {
		fc.assert(
			fc.property(fc.string(), (value) => {
				const out = iban(value);
				const groups = out === '' ? [] : out.split(' ');
				const shapeOk = groups.every((g, i) => g.length > 0 && (i === groups.length - 1 ? g.length <= 4 : g.length === 4));
				return shapeOk && iban(out) === out;
			})
		);
	});
});

describe('shiftMonth (properties)', () => {
	it('always yields YYYY-MM and shifting by 0 is the identity', () => {
		fc.assert(
			fc.property(month, fc.integer({ min: -1200, max: 1200 }), (mo, delta) => {
				return /^\d{4}-(0[1-9]|1[0-2])$/.test(shiftMonth(ym(mo), delta)) && shiftMonth(ym(mo), 0) === ym(mo);
			})
		);
	});

	it('round-trips: shifting by d and then -d returns the start month', () => {
		fc.assert(
			fc.property(month, fc.integer({ min: -1200, max: 1200 }), (mo, delta) => shiftMonth(shiftMonth(ym(mo), delta), -delta) === ym(mo))
		);
	});

	it('is additive: shift(a) then shift(b) equals shift(a + b)', () => {
		fc.assert(
			fc.property(
				month,
				fc.integer({ min: -600, max: 600 }),
				fc.integer({ min: -600, max: 600 }),
				(mo, a, b) => shiftMonth(shiftMonth(ym(mo), a), b) === shiftMonth(ym(mo), a + b)
			)
		);
	});

	it('moves forward in time for positive deltas (lexicographic order matches)', () => {
		fc.assert(fc.property(month, fc.integer({ min: 1, max: 1200 }), (mo, delta) => shiftMonth(ym(mo), delta) > ym(mo)));
	});
});

describe('formatters (properties)', () => {
	it('money, number and percent never throw for any finite number and return text', () => {
		fc.assert(
			fc.property(fc.double({ noNaN: true }), (n) => {
				return money(n).length > 0 && number(n).length > 0 && percent(n).length > 0 && money(String(n)).length > 0;
			})
		);
	});

	it('fileSize never shows zero', () => {
		fc.assert(fc.property(fc.nat(), (bytes) => /^[1-9][\d.,]*\s?(kB|MB)$/.test(fileSize(bytes))));
	});

	it('money of arbitrary numeric strings never throws', () => {
		fc.assert(fc.property(fc.string(), (s) => typeof money(s) === 'string'));
	});

	it('day and monthLabel never throw for valid dates and day contains the year', () => {
		fc.assert(
			fc.property(fc.date({ min: new Date('1000-01-01'), max: new Date('9000-12-31'), noInvalidDate: true }), (d) => {
				const iso = d.toISOString();
				return day(iso).includes(String(Number(iso.slice(0, 4)))) && monthLabel(iso.slice(0, 7)).length > 0;
			})
		);
	});
});
