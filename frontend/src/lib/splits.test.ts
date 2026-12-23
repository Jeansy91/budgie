import { describe, expect, it } from 'vitest';
import {
	aggregate,
	assignRest,
	emptyRow,
	fillFirst,
	fromCents,
	inputText,
	isNegative,
	parseAmount,
	partIn,
	problem,
	remaining,
	rowsFromItems,
	rowsFromShares,
	signOf,
	sumRows,
	toCents,
	toggleSign,
	toShares,
	type Row,
	countedCents,
	editableCategory
} from './splits';

const row = (amount: string, category_id: number | null = 1, name = 'x', key = 0): Row => ({
	...emptyRow(key, category_id),
	amount,
	name
});

describe('parseAmount', () => {
	it.each([
		['12,34', 1234],
		['12.34', 1234],
		['12,3', 1230],
		['12', 1200],
		['12,', 1200],
		[',5', 50],
		['0.05', 5],
		['1.234,56', 123456],
		['1,234.56', 123456],
		['1.234', 123400],
		['1,234', 123400],
		['1.234.567', 123456700],
		['-0,50', -50],
		['−0,50', -50],
		['+3', 300],
		[' 1 234,50 € ', 123450],
		['-0', 0]
	])('reads %j', (text, cents) => expect(parseAmount(text)).toBe(cents));

	it.each(['', ' ', '-', ',', 'abc', '1,2,3', '12.34.56', '1.234.56', '0,123', '12,3456', '1,23,456', '1e3', '--1', '99999999999'])(
		'rejects %j',
		(text) => expect(parseAmount(text)).toBeNull()
	);
});

describe('toggleSign', () => {
	it.each([
		['0,50', '-0,50'],
		['-0,50', '0,50'],
		['−0,50', '0,50'],
		['+3', '-3'],
		[' 12 ', '-12'],
		['', ''],
		['  ', '']
	])('turns %j into %j', (text, out) => expect(toggleSign(text)).toBe(out));

	it('detects the minus', () => {
		expect(isNegative(' -1')).toBe(true);
		expect(isNegative('1-')).toBe(false);
	});
});

describe('cents', () => {
	it('converts API strings and typed text', () => {
		expect(toCents('-12.50')).toBe(-1250);
		expect(toCents('0.29')).toBe(29);
		expect(fromCents(-5)).toBe('-0.05');
		expect(fromCents(123400)).toBe('1234.00');
		expect(inputText(-150, ',')).toBe('-1,50');
		expect(inputText(150, '.')).toBe('1.50');
	});

	it('derives the sign from the booking', () => {
		expect(signOf('-3.00')).toBe(-1);
		expect(signOf('3.00')).toBe(1);
	});
});

describe('rows', () => {
	it('sums and computes the difference, ignoring unreadable amounts', () => {
		const rows = [row('10'), row('-1,50'), row(''), row('??')];
		expect(sumRows(rows)).toBe(850);
		expect(remaining(1000, rows)).toBe(150);
	});

	it('assigns the rest to the empty last row or a new one', () => {
		expect(assignRest(1000, [row('4'), row('')], 9, ',').map((r) => r.amount)).toEqual(['4', '6,00']);
		const added = assignRest(1000, [row('4'), row('3')], 9, ',');
		expect(added.map((r) => r.amount)).toEqual(['4', '3', '3,00']);
		expect(added[2]).toMatchObject({ key: 9, category_id: null });
		const exact = [row('10')];
		expect(assignRest(1000, exact, 9, ',')).toBe(exact);
		expect(assignRest(1000, [], 9, ',').map((r) => r.amount)).toEqual(['10,00']);
	});

	it('lets the first row hold what the others leave over', () => {
		expect(fillFirst(1000, [row('10'), row('2,5')], ',')[0].amount).toBe('7,50');
		expect(fillFirst(1000, [row('10'), row('12')], ',')[0].amount).toBe('');
		expect(fillFirst(1000, [], ',')).toEqual([]);
	});
});

describe('problem', () => {
	it('names what blocks saving a split', () => {
		expect(problem('split', 1000, [row('10')])).toBe('fewRows');
		expect(problem('split', 1000, [row('10'), row('')])).toBe('amount');
		expect(problem('split', 1000, [row('10'), row('0')])).toBe('amount');
		expect(problem('split', 1000, [row('5'), row('5', null)])).toBe('category');
		expect(problem('split', 1000, [row('5'), row('4')])).toBe('difference');
		expect(problem('split', 1000, [row('11', 1, ''), row('-1', 2, '')])).toBeNull();
	});

	it('accepts a single receipt item but wants names', () => {
		expect(problem('receipt', 1000, [])).toBe('fewRows');
		expect(problem('receipt', 1000, [row('10')])).toBeNull();
		expect(problem('receipt', 1000, [row('10'), row('0')])).toBeNull();
		expect(problem('receipt', 1000, [row('10', 1, ' ')])).toBe('name');
	});
});

describe('API conversion', () => {
	it('signs typed amounts like the transaction', () => {
		expect(toShares([row('12,00', 3, ' Soap '), row('-0,50', 4, '')], -1)).toEqual([
			{ category_id: 3, amount: '-12.00', description: 'Soap' },
			{ category_id: 4, amount: '0.50', description: '' }
		]);
	});

	it('shows shares and receipt items as typed', () => {
		expect(rowsFromShares([{ category_id: 1, amount: '-3.00', description: 'a' }], -1, ',')[0]).toMatchObject({
			name: 'a',
			amount: '3,00'
		});
		const items = rowsFromItems(
			[
				{ name: 'Milk', quantity: '2', amount: '-1.98', category_id: 1, category_source: 'learned' },
				{ name: 'Discount', quantity: null, amount: '0.50', category_id: null, category_source: null }
			],
			-1,
			'.'
		);
		expect(items.map((r) => [r.amount, r.learned])).toEqual([
			['1.98', true],
			['-0.50', false]
		]);
	});
});

describe('aggregate and partIn', () => {
	it('sums per category and drops zero sums', () => {
		expect(
			aggregate([
				{ category_id: 2, cents: -100 },
				{ category_id: 1, cents: -50 },
				{ category_id: 2, cents: -20 },
				{ category_id: 3, cents: -25 },
				{ category_id: 3, cents: 25 }
			])
		).toEqual([
			{ category_id: 2, cents: -120 },
			{ category_id: 1, cents: -50 }
		]);
	});

	it('adds up the shares of the filtered categories', () => {
		const shares = [
			{ category_id: 1, amount: '-15.00', description: '' },
			{ category_id: 2, amount: '-5.00', description: '' },
			{ category_id: null, amount: '-1.00', description: '' }
		];
		expect(partIn(shares, new Set([1]))).toBe(-1500);
		expect(partIn(shares, new Set([1, 2]))).toBe(-2000);
		expect(partIn(shares, new Set())).toBe(0);
	});
});

describe('editableCategory', () => {
	it('starts empty for a split, so saving keeps the shares', () => {
		expect(editableCategory({ category_id: 3, category_source: 'split' })).toBeNull();
		expect(editableCategory({ category_id: 3, category_source: 'manual' })).toBe(3);
		expect(editableCategory({ category_id: null, category_source: null })).toBeNull();
	});
});

describe('countedCents', () => {
	const share = (category_id: number | null, amount: string) => ({ category_id, amount, description: '' });
	const split = { amount: '-30.00', category_source: 'split', splits: [share(1, '-25.00'), share(null, '-8.00'), share(2, '3.00')] };

	it('counts the whole amount without a category filter', () => {
		expect(countedCents(split, new Set(), false)).toBe(-3000);
	});

	it('counts the matching shares of a split', () => {
		expect(countedCents(split, new Set([1]), false)).toBe(-2500);
		expect(countedCents(split, new Set([1, 2]), false)).toBe(-2200);
		expect(countedCents(split, new Set(), true)).toBe(-800);
		expect(countedCents(split, new Set([2]), true)).toBe(-500);
	});

	it('counts unsplit transactions in full', () => {
		expect(countedCents({ amount: '-4.50', category_source: 'manual', splits: [] }, new Set([1]), false)).toBe(-450);
	});
});
