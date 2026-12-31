<!--
	Dialog to move a subcategory to another main category or to merge a category into another one.
	Mount it for one action; it stays open on API errors.
-->
<script lang="ts">
	import { api, updateCategory } from '#lib/api.ts';
	import { budgetNote } from '#lib/budgets/budgets.ts';
	import { findCategory, findNameConflict, kindChange, mergeOptions, mergeOverlap, moveOptions } from '#lib/categories/categories.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import Modal from '#lib/ui/Modal.svelte';
	import Select from '#lib/ui/Select.svelte';
	import type { BudgetPeriod, Category } from '#lib/types.ts';
	import CircleAlert from '@lucide/svelte/icons/circle-alert';

	let {
		action,
		source,
		categories,
		budgeted,
		onclose,
		ondone
	}: {
		action: 'move' | 'merge';
		source: Category;
		categories: Category[];
		/** Categories with a budget and its period */
		budgeted: ReadonlyMap<number, BudgetPeriod>;
		onclose: () => void;
		/** Called after a successful change with the category that now holds the content */
		ondone: (id: number) => void | Promise<void>;
	} = $props();

	let targetId = $state<number | null>(null);
	let saving = $state(false);
	let error = $state('');

	let isMain = $derived(source.parent_id === null);
	let options = $derived(action === 'move' ? moveOptions(categories, source) : mergeOptions(categories, source));
	let target = $derived(targetId === null ? undefined : findCategory(categories, targetId));
	// Moving onto a same-named subcategory is only possible as a merge
	let conflict = $derived(action === 'move' && target ? findNameConflict(target.category, source) : undefined);
	let kinds = $derived(target ? kindChange(source, target.category) : null);
	let overlap = $derived(action === 'merge' && isMain && target ? mergeOverlap(source, target.category) : null);
	let merging = $derived(action === 'merge' || !!conflict);
	let budget = $derived(target ? budgetNote(merging ? 'merge' : 'move', source, conflict ?? target.category, budgeted) : null);

	const quoted = (names: string[]) => names.map((text) => t('common.quoted', { text })).join(', ');

	async function submit(e: SubmitEvent) {
		e.preventDefault();
		if (targetId === null || saving) return;
		const resultId = action === 'merge' ? targetId : (conflict?.id ?? source.id);
		saving = true;
		error = '';
		try {
			if (merging) await api(`/categories/${source.id}/merge`, { method: 'POST', body: { target_id: resultId } });
			else await updateCategory(source.id, { parent_id: targetId });
			await ondone(resultId);
		} catch (err) {
			error = (err as Error).message;
		} finally {
			saving = false;
		}
	}

	const formId = $props.id();
	let targetLabel = $derived(action === 'move' || isMain ? t('categories.targetMain') : t('categories.targetSub'));
</script>

<Modal
	open
	title={t(action === 'move' ? 'categories.moveTitle' : 'categories.mergeTitle', { name: source.name })}
	width="28rem"
	closable={!saving}
	{onclose}
>
	<form id={formId} onsubmit={submit}>
		{#if error}<div class="error" role="alert"><CircleAlert size={18} /> <span>{error}</span></div>{/if}
		<div class="field">
			<span>{targetLabel}</span>
			<Select
				{options}
				value={targetId as number}
				onchange={(id) => {
					targetId = id;
					error = '';
				}}
				label={targetLabel}
				placeholder={t('categories.chooseTarget')}
				searchable
				searchPlaceholder={t('categorySelect.search')}
				disabled={saving}
			/>
		</div>
		{#if target && conflict}
			<div class="warn">
				<CircleAlert size={18} />
				<span>{t('categories.moveConflict', { target: target.category.name, name: source.name })}</span>
			</div>
		{:else if target && action === 'merge'}
			<p>
				{t('categories.mergeSummary', {
					name: source.name,
					target: target.parent ? `${target.parent.name} › ${target.category.name}` : target.category.name
				})}
			</p>
			{#if overlap?.combined.length}
				<p>{t('categories.mergeCombined', { names: quoted(overlap.combined), count: overlap.combined.length })}</p>
			{/if}
			{#if overlap?.moved.length}
				<p>
					{t(overlap.combined.length ? 'categories.mergeMovedRest' : 'categories.mergeMoved', { target: target.category.name })}
				</p>
			{/if}
		{/if}
		{#if budget?.combined && budget.targetApplies}
			<p>{t('categories.budgetMixed')}</p>
		{:else if budget?.combined}
			<p>{t('categories.budgetAdded')}</p>
		{:else if budget?.targetApplies}
			<p>{t('categories.budgetTargetApplies')}</p>
		{/if}
		{#if budget?.ignored}<p>{t('categories.budgetIgnored')}</p>{/if}
		{#if kinds}
			<p class="muted">
				{t('categories.kindNote', { from: t(`categories.kind.${kinds.from}`), to: t(`categories.kind.${kinds.to}`) })}
			</p>
		{/if}
	</form>
	{#snippet footer()}
		<button type="button" class="ghost" disabled={saving} onclick={onclose}>{t('common.cancel')}</button>
		<button form={formId} disabled={targetId === null || saving}>
			{saving ? t('common.saving') : t(merging ? 'categories.merge' : 'categories.move')}
		</button>
	{/snippet}
</Modal>

<style>
	form {
		display: flex;
		flex-direction: column;
		gap: 0.85rem;
		overflow-wrap: anywhere;
	}
	form :global(.select-trigger) {
		width: 100%;
	}
	p,
	.error,
	.warn {
		margin: 0;
	}
</style>
