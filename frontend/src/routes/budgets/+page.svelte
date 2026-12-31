<script lang="ts">
	import { page } from '$app/state';
	import { getBudgets, listCategories } from '#lib/api.ts';
	import BudgetBar from '#lib/budgets/BudgetBar.svelte';
	import BudgetDialog from '#lib/budgets/BudgetDialog.svelte';
	import { carried, groupBudgets, progress, transactionsLink, type BudgetGroup } from '#lib/budgets/budgets.ts';
	import { colorFor } from '#lib/colors.ts';
	import { currentMonth, money } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import OverviewHead from '#lib/overview/OverviewHead.svelte';
	import type { Budget, BudgetOverview, Category } from '#lib/types.ts';
	import Pencil from '@lucide/svelte/icons/pencil';
	import PiggyBank from '@lucide/svelte/icons/piggy-bank';
	import Plus from '@lucide/svelte/icons/plus';
	import Info from '@lucide/svelte/icons/info';

	let month = $derived(page.url.searchParams.get('month') ?? currentMonth());
	let categories = $state<Category[]>([]);
	let data = $state<BudgetOverview | null>(null);
	let error = $state('');
	// null: closed; category null: add a budget
	let dialog = $state<{ category: number | null } | null>(null);

	listCategories()
		.then((tree) => (categories = tree))
		.catch((e) => (error = e.message));

	// Answers for a month that is no longer shown are ignored
	async function load(m: string) {
		try {
			const result = await getBudgets(m);
			if (m !== month) return;
			data = result;
			error = '';
		} catch (e) {
			if (m === month) error = (e as Error).message;
		}
	}
	$effect(() => {
		load(month);
	});

	let shown = $derived(data?.month === month ? data : null);
	let monthly = $derived(shown ? groupBudgets(shown.budgets, categories, 'month') : []);
	let yearly = $derived(shown ? groupBudgets(shown.budgets, categories, 'year') : []);
	let hasMonthly = $derived(!!shown?.budgets.some((b) => b.period === 'month'));
	let hasYearly = $derived(!!shown?.budgets.some((b) => b.period === 'year'));
	let total = $derived(shown ? progress(shown.total_spent, shown.total_available) : null);
	let overspent = $derived(shown ? shown.budgets.filter((b) => progress(b.spent, b.available).over).length : 0);

	async function saved() {
		dialog = null;
		await load(month);
	}
</script>

<svelte:head><title>{t('budgets.tab')} · Budgie</title></svelte:head>

<OverviewHead {month} />

{#if error}<div class="error">{error}</div>{/if}

{#snippet row(b: Budget, color: string | undefined)}
	{@const state = progress(b.spent, b.available)}
	{@const carry = carried(b)}
	<div class="row" class:sub={!color}>
		<a href={transactionsLink(b, month)}>
			<span class="title">
				<span class="name">
					{#if color}<span class="dot" style:background={color}></span>{/if}
					{b.name}
				</span>
				<span class="figures">
					<strong>{money(b.spent)}</strong>
					<span class="muted">{t('budgets.of', { amount: money(b.available) })}</span>
				</span>
			</span>
			{#if carry}
				<span class="small muted">
					{t(carry.negative ? 'budgets.carriedMinus' : 'budgets.carriedPlus', {
						amount: money(b.amount),
						carried: money(carry.value)
					})}
				</span>
			{:else if b.carry_over}
				<span class="small muted">{t('budgets.carryingOver')}</span>
			{/if}
			{#if b.leaves_out_yearly}
				<span class="small muted">{t('budgets.withoutYearly')}</span>
			{/if}
			<BudgetBar {state} />
			<span class="status small" class:over={state.over}>
				{t(state.over ? 'budgets.over' : 'budgets.left', { amount: money(Math.abs(state.left)) })}
			</span>
			{#if Number(b.private_spent) !== 0}
				<span class="small muted">{t('budgets.private', { amount: money(b.private_spent) })}</span>
			{/if}
		</a>
		<button
			type="button"
			class="ghost icon"
			title={t('budgets.edit', { name: b.name })}
			aria-label={t('budgets.edit', { name: b.name })}
			onclick={() => (dialog = { category: b.category_id })}
		>
			<Pencil size={16} />
		</button>
	</div>
{/snippet}

{#snippet list(groups: BudgetGroup[])}
	<div class="groups">
		{#each groups as g (g.main.id)}
			<div class="group">
				{#if g.own}
					{@render row(g.own, colorFor(g.index))}
				{:else}
					<div class="heading">
						<span class="dot" style:background={colorFor(g.index)}></span>
						{g.main.name}
					</div>
				{/if}
				{#each g.subs as b (b.category_id)}
					{@render row(b, undefined)}
				{/each}
				{#if g.subsExceed}
					<p class="hint small muted"><Info size={15} /> <span>{t('budgets.subsExceed')}</span></p>
				{/if}
			</div>
		{/each}
	</div>
{/snippet}

{#if shown && total}
	{#if shown.budgets.length === 0}
		<div class="card empty">
			<PiggyBank size={28} />
			<strong>{t('budgets.emptyTitle')}</strong>
			<p class="muted">{t('budgets.emptyText')}</p>
			<button onclick={() => (dialog = { category: null })}><Plus size={18} /> {t('budgets.add')}</button>
		</div>
	{:else}
		<section class="tiles" class:no-hero={!hasMonthly}>
			{#if hasMonthly}
				<div class="hero">
					<span class="label">{t(total.over ? 'budgets.overTile' : 'budgets.leftTile')}</span>
					<strong class="big">{money(Math.abs(total.left))}</strong>
					<span class="track" aria-hidden="true"><span style:width="{total.pct}%"></span></span>
					<span class="label">{t('budgets.ofTotal', { spent: money(shown.total_spent), amount: money(shown.total_available) })}</span>
				</div>
			{/if}
			<div class="card tile">
				<span class="label">{t('budgets.overspentTile')}</span>
				<strong>{t('budgets.overspentCount', { over: overspent, count: shown.budgets.length })}</strong>
				<span class="label">{t('budgets.overspentUnit', { count: shown.budgets.length })}</span>
			</div>
			<div class="card tile">
				<span class="label">{t('budgets.unbudgetedTile')}</span>
				<strong>{money(shown.unbudgeted)}</strong>
				{#if Number(shown.uncategorized) !== 0}
					<a class="label" href="/transactions/review">
						{t('budgets.uncategorized', { amount: money(shown.uncategorized) })}
					</a>
				{/if}
			</div>
		</section>

		{#if hasMonthly}
			<section class="card">
				<h2>{t('budgets.listTitle')}</h2>
				{@render list(monthly)}
				<p class="small muted note">{t('budgets.sharedOnly')}</p>
			</section>
		{/if}

		{#if hasYearly}
			<section class="card">
				<h2>{t('budgets.yearTitle', { year: month.slice(0, 4) })}</h2>
				{@render list(yearly)}
				<p class="small muted note">{t('budgets.yearNote')}</p>
			</section>
		{/if}

		<button class="secondary" onclick={() => (dialog = { category: null })}><Plus size={18} /> {t('budgets.add')}</button>
	{/if}
{/if}

{#if dialog && shown}
	<BudgetDialog {month} {categories} budgets={shown.budgets} category={dialog.category} onclose={() => (dialog = null)} ondone={saved} />
{/if}

<style>
	.empty {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 0.6rem;
		text-align: center;
		padding: 2rem 1.25rem;
		color: var(--accent-strong);
	}
	.empty strong {
		color: var(--text);
	}
	.empty p {
		max-width: 32rem;
		margin: 0;
	}
	.tiles {
		display: grid;
		grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr) minmax(0, 1fr);
		gap: 1rem;
		margin-bottom: 1rem;
	}
	.label {
		font-size: 0.8rem;
		font-weight: 550;
		color: var(--muted);
		overflow-wrap: anywhere;
	}
	a.label {
		color: var(--accent-strong);
	}
	.hero {
		display: flex;
		flex-direction: column;
		gap: 0.4rem;
		padding: 1.4rem 1.5rem;
		border-radius: var(--radius);
		background: var(--gradient);
		color: #fff;
		box-shadow: 0 12px 30px rgb(16 185 129 / 0.3);
	}
	.hero .label {
		color: rgb(255 255 255 / 0.9);
	}
	.big {
		font-size: 2.2rem;
		font-weight: 750;
		letter-spacing: -0.03em;
		font-variant-numeric: tabular-nums;
	}
	.track {
		height: 8px;
		border-radius: 99px;
		background: rgb(255 255 255 / 0.3);
		overflow: hidden;
	}
	.track span {
		display: block;
		height: 100%;
		background: #fff;
	}
	.tile {
		display: flex;
		flex-direction: column;
		justify-content: center;
		gap: 0.2rem;
		margin: 0;
	}
	.tile strong {
		font-size: 1.45rem;
		font-weight: 700;
		font-variant-numeric: tabular-nums;
	}
	.tiles.no-hero {
		grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
	}
	.groups {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(min(360px, 100%), 1fr));
		gap: 0.75rem 2rem;
		align-items: start;
	}
	.group {
		min-width: 0;
	}
	.heading {
		display: flex;
		align-items: center;
		gap: 0.55rem;
		padding: 0.5rem 0;
		font-weight: 600;
		overflow-wrap: anywhere;
	}
	.row {
		display: flex;
		align-items: center;
		gap: 0.25rem;
	}
	.row.sub {
		padding-left: 1.15rem;
	}
	.row a {
		flex: 1;
		min-width: 0;
		display: flex;
		flex-direction: column;
		gap: 0.3rem;
		padding: 0.55rem 0.5rem;
		margin-left: -0.5rem;
		border-radius: 10px;
		color: var(--text);
		text-decoration: none;
	}
	.row a:hover {
		background: var(--surface-2);
	}
	.row button {
		flex: none;
	}
	.title {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		align-items: baseline;
		gap: 0.1rem 0.75rem;
	}
	.name {
		min-width: 0;
		font-weight: 600;
		overflow-wrap: anywhere;
	}
	.name .dot {
		margin-right: 0.45rem;
	}
	.sub .name {
		font-weight: 500;
		font-size: 0.93rem;
	}
	.figures {
		font-variant-numeric: tabular-nums;
		font-size: 0.93rem;
	}
	.status {
		color: var(--muted);
	}
	.status.over {
		color: var(--expense);
		font-weight: 600;
	}
	.hint {
		display: flex;
		gap: 0.4rem;
		align-items: flex-start;
		margin: 0.2rem 0 0;
	}
	.hint :global(svg) {
		flex: none;
		margin-top: 0.15rem;
	}
	.note {
		margin: 1rem 0 0;
	}
	@media (max-width: 900px) {
		.tiles {
			grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
		}
		.hero {
			grid-column: 1 / -1;
		}
	}
</style>
