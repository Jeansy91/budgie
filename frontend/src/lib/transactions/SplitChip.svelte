<!-- Stands in for the category select of a split transaction in the list; opens the details. -->
<script lang="ts">
	import { NONE_COLOR } from '#lib/colors.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import type { Share } from '#lib/types.ts';
	import TriangleAlert from '@lucide/svelte/icons/triangle-alert';

	let {
		splits,
		labels,
		colors,
		onclick
	}: {
		splits: Share[];
		labels: Map<number, string>;
		colors: Map<number, string>;
		onclick: () => void;
	} = $props();

	let ids = $derived([...new Set(splits.map((s) => s.category_id))]);
	let names = $derived(ids.map((id) => (id === null ? t('split.uncategorized') : (labels.get(id) ?? ''))).join(', '));
</script>

<button type="button" title={t('split.chipTitle', { categories: names })} {onclick}>
	<span class="dots" aria-hidden="true">
		{#each ids.slice(0, 5) as id (id)}
			<span class="dot" style:background={colors.get(id ?? -1) ?? NONE_COLOR}></span>
		{/each}
	</span>
	<span class="truncate">{t('split.chip', { count: splits.length })}</span>
	{#if ids.includes(null)}
		<span class="missing" role="img" aria-label={t('split.uncategorized')}><TriangleAlert size={14} /></span>
	{/if}
</button>

<style>
	button {
		width: 220px;
		min-width: 0;
		justify-content: flex-start;
		gap: 0.5rem;
		padding: 0.5rem 0.85rem;
		/* Same height as the category pill, so the rows line up */
		min-height: 2.35rem;
		background: var(--surface-2);
		color: var(--text);
		box-shadow: none;
		font-size: 0.85rem;
		font-weight: 500;
	}
	button:hover {
		background: var(--surface-3);
		filter: none;
		box-shadow: none;
	}
	button:focus-visible {
		box-shadow: var(--ring);
	}
	.dots {
		display: flex;
		flex: none;
		gap: 0.15rem;
	}
	.missing {
		display: flex;
		flex: none;
		margin-left: auto;
		color: var(--warn);
	}
	@media (max-width: 760px) {
		button {
			width: 100%;
		}
	}
</style>
