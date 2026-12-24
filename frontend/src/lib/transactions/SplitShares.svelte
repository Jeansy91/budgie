<!-- The shares of a split transaction in the detail panel, with edit and undo. -->
<script lang="ts">
	import { colorFor, NONE_COLOR } from '#lib/colors.ts';
	import { categoryLabels, money } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import type { Category, Transaction } from '#lib/types.ts';
	import Pencil from '@lucide/svelte/icons/pencil';
	import Undo from '@lucide/svelte/icons/undo-2';

	let {
		tx,
		categories,
		onedit,
		onundo
	}: {
		tx: Transaction;
		categories: Category[];
		onedit: () => void;
		onundo: () => void;
	} = $props();

	let labels = $derived(categoryLabels(categories));
	let colors = $derived(new Map(categories.flatMap((main, i) => [main, ...main.children].map((c) => [c.id, colorFor(i)]))));
</script>

<ul>
	{#each tx.splits as share, i (i)}
		<li>
			<span class="dot" style:background={colors.get(share.category_id ?? -1) ?? NONE_COLOR}></span>
			<span class="what">
				<span class="label clamp-2" class:none={share.category_id === null}>
					{share.category_id === null ? t('split.uncategorized') : labels.get(share.category_id)}
				</span>
				{#if share.description}<span class="desc clamp-2" title={share.description}>{share.description}</span>{/if}
			</span>
			<span class="amount" class:pos={Number(share.amount) > 0}>{money(share.amount, tx.currency)}</span>
		</li>
	{/each}
</ul>
<div class="actions">
	<button type="button" class="secondary" onclick={onedit}><Pencil size={14} /> {t('split.edit')}</button>
	<button type="button" class="ghost" onclick={onundo}><Undo size={14} /> {t('split.undo')}</button>
</div>

<style>
	ul {
		list-style: none;
		margin: 0;
		padding: 0;
	}
	li {
		display: grid;
		grid-template-columns: auto minmax(0, 1fr) auto;
		gap: 0.6rem;
		align-items: baseline;
		padding: 0.4rem 0;
		font-size: 0.9rem;
	}
	li + li {
		border-top: 1px solid var(--border);
	}
	.what {
		display: grid;
		min-width: 0;
	}
	.label {
		font-weight: 550;
	}
	.label.none {
		color: var(--warn);
	}
	.desc {
		font-size: 0.8rem;
		color: var(--muted);
		overflow-wrap: anywhere;
	}
	.actions {
		display: flex;
		flex-wrap: wrap;
		gap: 0.4rem;
		margin-top: 0.6rem;
	}
	.actions button {
		padding: 0.35rem 0.75rem;
		font-size: 0.82rem;
	}
</style>
