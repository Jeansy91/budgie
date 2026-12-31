import { describe, expect, it } from 'vitest';
import {
	categoryOptions,
	findCategory,
	findNameConflict,
	kindChange,
	mergeOptions,
	mergeOverlap,
	moveOptions,
	sameName
} from '#lib/categories/categories.ts';
import { colorFor } from '#lib/colors.ts';
import type { Category, Kind } from '#lib/types.ts';

const sub = (id: number, name: string, parent_id: number, kind: Kind = 'expense'): Category => ({
	id,
	name,
	parent_id,
	kind,
	sort_order: 0,
	children: []
});
const main = (id: number, name: string, kind: Kind, ...names: [number, string][]): Category => ({
	id,
	name,
	parent_id: null,
	kind,
	sort_order: 0,
	children: names.map(([childId, child]) => sub(childId, child, id, kind))
});

const food = main(1, 'Food', 'expense', [11, 'Groceries'], [12, 'Other']);
const home = main(2, 'Home', 'expense', [21, 'other'], [22, 'Rent']);
const work = main(3, 'Work', 'income', [31, 'Salary']);
const tree = [food, home, work];

describe('sameName', () => {
	it('ignores case', () => {
		expect(sameName('Straße', 'STRASSE')).toBe(true);
		expect(sameName('Übrige', 'übrige')).toBe(true);
		expect(sameName('Rent', 'Rents')).toBe(false);
	});
});

describe('findCategory', () => {
	it('finds main categories and subcategories with their parent', () => {
		expect(findCategory(tree, 2)).toEqual({ category: home, parent: null });
		expect(findCategory(tree, 22)).toEqual({ category: home.children[1], parent: home });
		expect(findCategory(tree, 99)).toBeUndefined();
	});
});

describe('moveOptions', () => {
	it('lists the other main categories in their card colors', () => {
		expect(moveOptions(tree, home.children[0])).toEqual([
			{ value: 1, label: 'Food', color: colorFor(0) },
			{ value: 3, label: 'Work', color: colorFor(2) }
		]);
	});
});

describe('mergeOptions', () => {
	it('lists all other subcategories grouped by main category', () => {
		expect(mergeOptions(tree, food.children[0])).toEqual([
			{ value: 12, label: 'Other', group: 'Food', color: colorFor(0) },
			{ value: 21, label: 'other', group: 'Home', color: colorFor(1) },
			{ value: 22, label: 'Rent', group: 'Home', color: colorFor(1) },
			{ value: 31, label: 'Salary', group: 'Work', color: colorFor(2) }
		]);
	});

	it('lists only the other main categories for a main category', () => {
		expect(mergeOptions(tree, food).map((o) => o.value)).toEqual([2, 3]);
	});
});

describe('findNameConflict', () => {
	it('finds the same-named subcategory of the target', () => {
		expect(findNameConflict(home, food.children[1])?.id).toBe(21);
		expect(findNameConflict(work, food.children[1])).toBeUndefined();
		expect(findNameConflict(food, food.children[1])).toBeUndefined();
	});
});

describe('mergeOverlap', () => {
	it('splits the subcategories into combined and moved ones', () => {
		expect(mergeOverlap(food, home)).toEqual({ combined: ['Other'], moved: ['Groceries'] });
		expect(mergeOverlap(work, home)).toEqual({ combined: [], moved: ['Salary'] });
	});
});

describe('kindChange', () => {
	it('reports only differing kinds', () => {
		expect(kindChange(food, home)).toBeNull();
		expect(kindChange(food.children[0], work)).toEqual({ from: 'expense', to: 'income' });
	});
});

describe('categoryOptions', () => {
	const main = (id: number, kind: 'expense' | 'income', sub: number) => ({
		id,
		name: `M${id}`,
		parent_id: null,
		kind,
		sort_order: id,
		children: [{ id: sub, name: `S${sub}`, parent_id: id, kind, sort_order: 0, children: [] }]
	});
	const tree = [main(1, 'income', 2), main(3, 'expense', 4)];

	it('lists subcategories grouped by default', () => {
		expect(categoryOptions(tree).map((o) => [o.value, o.group])).toEqual([
			[2, 'M1'],
			[4, 'M3']
		]);
	});

	it('can include main categories and limit the kind, keeping the colors', () => {
		const options = categoryOptions(tree, { mains: true, kind: 'expense', mainHint: 'main' });
		expect(options.map((o) => [o.value, o.hint, o.indent, o.keywords])).toEqual([
			[3, 'main', undefined, undefined],
			[4, undefined, true, 'M3']
		]);
		expect(options[0].color).toBe(categoryOptions(tree)[1].color);
	});
});
