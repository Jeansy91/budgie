<script lang="ts">
	import { t } from '#lib/i18n/index.svelte.ts';
	import Select from '#lib/ui/Select.svelte';
	import type { SelectOption } from '#lib/ui/types.ts';
	import { colorFor } from '#lib/colors.ts';
	import type { Category } from '#lib/types.ts';

	let {
		categories,
		value = $bindable(),
		empty,
		triggerText,
		onchange
	}: {
		categories: Category[];
		value: number | null;
		empty?: string;
		/** Fixed text of the trigger button */
		triggerText?: string;
		onchange?: (value: number | null) => void;
	} = $props();

	let emptyLabel = $derived(empty ?? t('categorySelect.none'));

	// Subcategories grouped under their main category; the search also matches the main category name.
	let options = $derived<SelectOption<number | null>[]>([
		{ value: null, label: emptyLabel },
		...categories.flatMap((main, i) =>
			main.children.map((sub) => ({ value: sub.id, label: sub.name, group: main.name, color: colorFor(i) }))
		)
	]);
</script>

<Select
	{options}
	bind:value
	label={t('common.category')}
	placeholder={emptyLabel}
	{triggerText}
	searchable
	searchPlaceholder={t('categorySelect.search')}
	onchange={(v) => onchange?.(v)}
/>
