/** Pure helpers for moving and merging categories. */
import { colorFor } from '#lib/colors.ts';
import type { Category, Kind } from '#lib/types.ts';
import type { SelectOption } from '#lib/ui/types.ts';

/** Case-insensitive comparison of displayed names (upper-casing first folds e.g. "ß" to "ss"). */
const fold = (name: string) => name.toUpperCase().toLowerCase();

export const sameName = (a: string, b: string): boolean => fold(a) === fold(b);

export interface Located {
	category: Category;
	/** Main category above a subcategory, null for a main category */
	parent: Category | null;
}

export function findCategory(tree: Category[], id: number): Located | undefined {
	for (const main of tree) {
		if (main.id === id) return { category: main, parent: null };
		const sub = main.children.find((c) => c.id === id);
		if (sub) return { category: sub, parent: main };
	}
	return undefined;
}

/** Main categories as options, colored like their cards (by position in the full tree). */
function mainOptions(tree: Category[], excludeId: number | null): SelectOption<number>[] {
	return tree.flatMap((main, i) => (main.id === excludeId ? [] : [{ value: main.id, label: main.name, color: colorFor(i) }]));
}

/** Main categories a subcategory can be moved to: all but its current one. */
export function moveOptions(tree: Category[], sub: Category): SelectOption<number>[] {
	return mainOptions(tree, sub.parent_id);
}

/** Merge targets: other main categories for a main category, other subcategories (grouped) for a subcategory. */
export function mergeOptions(tree: Category[], source: Category): SelectOption<number>[] {
	if (source.parent_id === null) return mainOptions(tree, source.id);
	return tree.flatMap((main, i) =>
		main.children
			.filter((sub) => sub.id !== source.id)
			.map((sub) => ({ value: sub.id, label: sub.name, group: main.name, color: colorFor(i) }))
	);
}

/** The subcategory of `target` that has the same name as `sub`, if any. */
export function findNameConflict(target: Category, sub: Category): Category | undefined {
	return target.children.find((c) => c.id !== sub.id && sameName(c.name, sub.name));
}

/** What happens to the subcategories when the main category `source` is merged into `target`. */
export function mergeOverlap(source: Category, target: Category): { combined: string[]; moved: string[] } {
	const combined: string[] = [];
	const moved: string[] = [];
	for (const sub of source.children) {
		(findNameConflict(target, sub) ? combined : moved).push(sub.name);
	}
	return { combined, moved };
}

/** Old and new kind if transactions count differently afterwards, otherwise null. */
export function kindChange(source: Category, target: Category): { from: Kind; to: Kind } | null {
	return source.kind === target.kind ? null : { from: source.kind, to: target.kind };
}

/**
 * Options of a category dropdown. By default the subcategories grouped under their main category;
 * with `mains` the main categories can be chosen too, with their subcategories indented below.
 * `kind` limits the list; colors follow the position in the full tree either way.
 */
export function categoryOptions(
	tree: Category[],
	{ mains = false, mainHint, kind, exclude }: { mains?: boolean; mainHint?: string; kind?: Kind; exclude?: Kind } = {}
): SelectOption<number>[] {
	return tree.flatMap<SelectOption<number>>((main, i) => {
		if ((kind && main.kind !== kind) || main.kind === exclude) return [];
		const color = colorFor(i);
		if (!mains) return main.children.map((sub) => ({ value: sub.id, label: sub.name, group: main.name, color }));
		return [
			{ value: main.id, label: main.name, color, hint: mainHint },
			...main.children.map((sub) => ({ value: sub.id, label: sub.name, color, indent: true, keywords: main.name }))
		];
	});
}
