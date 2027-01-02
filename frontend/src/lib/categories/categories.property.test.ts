import * as fc from 'fast-check';
import { describe, it } from 'vitest';
import {
	findCategory,
	findNameConflict,
	kindChange,
	mergeOptions,
	mergeOverlap,
	moveOptions,
	sameName
} from '#lib/categories/categories.ts';
import type { Category, Kind } from '#lib/types.ts';

const kind = fc.constantFrom<Kind>('expense', 'income', 'transfer');
// Few distinct names in mixed case, so that collisions are common
const name = fc.oneof(fc.constantFrom('a', 'A', 'b', 'Other', 'other', 'Straße', 'STRASSE'), fc.string({ unit: 'binary' }));

/** A two-level tree with unique ids; subcategories inherit the kind. */
const trees = fc.array(fc.record({ name, kind, subs: fc.array(name, { maxLength: 5 }) }), { minLength: 1, maxLength: 5 }).map((mains) => {
	let id = 0;
	return mains.map((m): Category => {
		const mainId = ++id;
		const children = m.subs.map((n): Category => ({ id: ++id, name: n, parent_id: mainId, kind: m.kind, sort_order: 0, children: [] }));
		return { id: mainId, name: m.name, parent_id: null, kind: m.kind, sort_order: 0, children };
	});
});

const all = (tree: Category[]) => tree.flatMap((m) => [m, ...m.children]);

describe('categories (properties)', () => {
	it('sameName is reflexive, symmetric and ignores upper-casing', () => {
		fc.assert(fc.property(name, name, (a, b) => sameName(a, a) && sameName(a, b) === sameName(b, a) && sameName(a, a.toUpperCase())));
	});

	it('findCategory finds every category with its parent', () => {
		fc.assert(
			fc.property(trees, (tree) =>
				all(tree).every((c) => {
					const found = findCategory(tree, c.id);
					return found?.category === c && (found.parent?.id ?? null) === c.parent_id;
				})
			)
		);
	});

	it('options never contain the source and stay on the same level', () => {
		fc.assert(
			fc.property(trees, (tree) =>
				all(tree).every((source) => {
					const level = all(tree).filter((c) => (c.parent_id === null) === (source.parent_id === null));
					const ids = mergeOptions(tree, source).map((o) => o.value);
					return ids.length === level.length - 1 && !ids.includes(source.id) && level.every((c) => c === source || ids.includes(c.id));
				})
			)
		);
	});

	it('moveOptions offers every main category except the current one', () => {
		fc.assert(
			fc.property(trees, (tree) =>
				tree
					.flatMap((m) => m.children)
					.every((sub) => {
						const ids = moveOptions(tree, sub).map((o) => o.value);
						return ids.length === tree.length - 1 && !ids.includes(sub.parent_id as number);
					})
			)
		);
	});

	it('mergeOverlap splits the subcategories according to name conflicts', () => {
		fc.assert(
			fc.property(trees, (tree) =>
				tree.every((source) =>
					tree.every((target) => {
						if (source === target) return true;
						const { combined, moved } = mergeOverlap(source, target);
						return (
							combined.length + moved.length === source.children.length &&
							combined.every((n) => target.children.some((c) => sameName(c.name, n))) &&
							moved.every((n) => !target.children.some((c) => sameName(c.name, n))) &&
							source.children.every((s) => !!findNameConflict(target, s) === combined.includes(s.name))
						);
					})
				)
			)
		);
	});

	it('kindChange is null exactly for equal kinds', () => {
		fc.assert(
			fc.property(trees, (tree) =>
				tree.every((a) =>
					tree.every((b) => {
						const change = kindChange(a, b);
						return a.kind === b.kind ? change === null : change?.from === a.kind && change.to === b.kind;
					})
				)
			)
		);
	});
});
