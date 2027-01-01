<script lang="ts">
	import { t } from '#lib/i18n/index.svelte.ts';
	import Select from '#lib/ui/Select.svelte';
	import type { SelectOption } from '#lib/ui/types.ts';
	import { categoryOptions } from '#lib/categories/categories.ts';
	import type { Category, Kind } from '#lib/types.ts';

	let {
		categories,
		value = $bindable(),
		empty,
		triggerText,
		mains = false,
		kind,
		exclude,
		disabled = false,
		onchange
	}: {
		categories: Category[];
		value: number | null;
		empty?: string;
		/** Fixed text of the trigger button */
		triggerText?: string;
		/** Main categories can be chosen as well; there is no "no category" entry then */
		mains?: boolean;
		/** Only categories of this kind */
		kind?: Kind;
		/** No categories of this kind */
		exclude?: Kind;
		disabled?: boolean;
		onchange?: (value: number | null) => void;
	} = $props();

	let emptyLabel = $derived(empty ?? t('categorySelect.none'));

	// The search also matches the main category name.
	let options = $derived<SelectOption<number | null>[]>([
		...(mains ? [] : [{ value: null, label: emptyLabel }]),
		...categoryOptions(categories, { mains, kind, exclude, mainHint: t('categories.mainCategory') })
	]);
</script>

<Select
	{options}
	bind:value
	label={t('common.category')}
	placeholder={emptyLabel}
	{triggerText}
	{disabled}
	searchable
	searchPlaceholder={t('categorySelect.search')}
	onchange={(v) => onchange?.(v)}
/>
