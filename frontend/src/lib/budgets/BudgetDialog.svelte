<!-- Dialog to add, change or remove the monthly or yearly budget of a category from the shown month on. Mount it for one action. -->
<script lang="ts">
	import { untrack } from 'svelte';
	import { getBudgetSuggestion, setBudget } from '#lib/api.ts';
	import { parseAmount } from '#lib/amount.ts';
	import CategorySelect from '#lib/categories/CategorySelect.svelte';
	import { money, monthLabel, number } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import Modal from '#lib/ui/Modal.svelte';
	import NumberInput from '#lib/ui/NumberInput.svelte';
	import RadioGroup from '#lib/ui/RadioGroup.svelte';
	import Switch from '#lib/ui/Switch.svelte';
	import type { Budget, BudgetPeriod, Category } from '#lib/types.ts';
	import CircleAlert from '@lucide/svelte/icons/circle-alert';

	let {
		month,
		categories,
		budgets,
		category = null,
		onclose,
		ondone
	}: {
		month: string;
		categories: Category[];
		/** Budgets of the month */
		budgets: Budget[];
		/** Category whose budget is changed, null to add one */
		category?: number | null;
		onclose: () => void;
		ondone: () => void | Promise<void>;
	} = $props();

	const amountOf = (id: number | null) => Number(budgets.find((b) => b.category_id === id)?.amount ?? 0);

	const carryOverOf = (id: number | null) => budgets.find((b) => b.category_id === id)?.carry_over ?? false;

	const periodOf = (id: number | null) => budgets.find((b) => b.category_id === id)?.period ?? 'month';

	const fixed = untrack(() => category !== null);
	let selected = $state(untrack(() => category));
	let amount = $state(untrack(() => amountOf(category)));
	let carryOver = $state(untrack(() => carryOverOf(category)));
	let period = $state<BudgetPeriod>(untrack(() => periodOf(category)));
	let periodOptions = $derived([
		{ value: 'month' as const, label: t('budgets.perMonth') },
		{ value: 'year' as const, label: t('budgets.perYear') }
	]);
	let existing = $derived(budgets.find((b) => b.category_id === selected));
	let suggestion = $state<number | null>(null);
	let saving = $state(false);
	let error = $state('');

	$effect(() => {
		const id = selected;
		const wanted = period;
		suggestion = null;
		if (id === null) return;
		getBudgetSuggestion(id, month, wanted)
			.then((d) => {
				// An amount of zero or less is no suggestion
				if (id === selected && wanted === period && Number(d.amount) > 0) suggestion = Number(d.amount);
			})
			.catch(() => {});
	});

	let amountLabel = $derived(t(period === 'year' ? 'budgets.amountYear' : 'budgets.amount'));
	const formatAmount = (value: number) => (value ? number(value, { useGrouping: false, maximumFractionDigits: 2 }) : '');
	function toNumber(text: string): number | null {
		const parsed = parseAmount(text);
		return parsed === null ? null : Number(parsed);
	}

	async function save(value: string | null) {
		if (selected === null || saving) return;
		saving = true;
		error = '';
		try {
			await setBudget(selected, month, period, value, period === 'month' && carryOver);
			await ondone();
		} catch (e) {
			error = (e as Error).message;
		} finally {
			saving = false;
		}
	}

	function submit(e: SubmitEvent) {
		e.preventDefault();
		if (selected === null) error = t('budgets.chooseCategory');
		else if (!(amount > 0)) error = t('budgets.enterAmount');
		else save(amount.toFixed(2));
	}

	const formId = $props.id();
</script>

<Modal open title={t(fixed ? 'budgets.editTitle' : 'budgets.add')} width="28rem" closable={!saving} {onclose}>
	<form id={formId} onsubmit={submit}>
		{#if error}<div class="error" role="alert"><CircleAlert size={18} /> <span>{error}</span></div>{/if}
		<div class="field">
			<span>{t('common.category')}</span>
			<CategorySelect
				{categories}
				value={selected}
				mains
				kind="expense"
				empty={t('categorySelect.choose')}
				disabled={fixed || saving}
				onchange={(id) => {
					selected = id;
					amount = amountOf(id);
					carryOver = carryOverOf(id);
					period = periodOf(id);
					error = '';
				}}
			/>
		</div>
		<RadioGroup options={periodOptions} bind:value={period} label={t('budgets.period')} disabled={saving} class="period" />
		<div class="field">
			<span>{amountLabel}</span>
			<NumberInput
				bind:value={amount}
				min={0}
				max={9999999999.99}
				step={10}
				label={amountLabel}
				format={formatAmount}
				parse={toNumber}
				disabled={saving}
				class="amount-input"
			/>
		</div>
		{#if suggestion !== null}
			<p class="average small">
				<span>{t(period === 'year' ? 'budgets.lastYear' : 'budgets.average', { amount: money(suggestion) })}</span>
				<button type="button" class="secondary" disabled={saving} onclick={() => (amount = suggestion!)}>
					{t('budgets.useAverage')}
				</button>
			</p>
		{/if}
		{#if period === 'month'}
			<Switch bind:checked={carryOver} disabled={saving} class="carry-over">
				<span class="carry-title">{t('budgets.carryOver')}</span>
				<span class="muted small">{t('budgets.carryOverHint')}</span>
			</Switch>
		{/if}
		<p class="muted small">
			{t('budgets.from', { month: monthLabel(month) })}
			{#if period === 'year'}{t('budgets.yearHint')}{/if}
		</p>
	</form>
	{#snippet footer()}
		{#if existing}
			<button type="button" class="danger remove" disabled={saving} onclick={() => save(null)}>{t('budgets.remove')}</button>
		{/if}
		<button type="button" class="ghost" disabled={saving} onclick={onclose}>{t('common.cancel')}</button>
		<button form={formId} disabled={saving}>{saving ? t('common.saving') : t('common.save')}</button>
	{/snippet}
</Modal>

<style>
	form {
		display: flex;
		flex-direction: column;
		gap: 0.85rem;
		overflow-wrap: anywhere;
	}
	form :global(.select-trigger),
	form :global(.amount-input) {
		width: 100%;
	}
	form :global(.period) {
		display: grid;
	}
	form :global(.carry-over) {
		align-items: flex-start;
	}
	form :global(.carry-over .text) {
		display: flex;
		flex-direction: column;
		gap: 0.15rem;
		min-width: 0;
	}
	p,
	.error {
		margin: 0;
	}
	.average {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 0.5rem;
	}
	.remove {
		margin-right: auto;
	}
</style>
