<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { api, getCategoryReport, listAccounts, listCategories } from '#lib/api.ts';
	import CategorySelect from '#lib/categories/CategorySelect.svelte';
	import { colorFor } from '#lib/colors.ts';
	import { currentMonth, money, monthLabel, percent } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import OverviewHead from '#lib/overview/OverviewHead.svelte';
	import HistoryChart from '#lib/reports/HistoryChart.svelte';
	import { change, defaultCategory, findCategory, hasValues, share, transactionsLink } from '#lib/reports/reports.ts';
	import type { Account, Category, CategoryReport, Overview } from '#lib/types.ts';
	import { Select, type SelectOption } from '#lib/ui/index.ts';

	let month = $derived(page.url.searchParams.get('month') ?? currentMonth());
	let urlCategory = $derived(page.url.searchParams.get('category'));
	let accountId = $state('');
	let accounts = $state<Account[]>([]);
	let accountOptions = $derived<SelectOption<string>[]>([
		{ value: '', label: t('transactions.allAccounts') },
		...accounts.map((a) => ({ value: String(a.id), label: a.name, hint: a.iban ? '…' + a.iban.slice(-4) : undefined }))
	]);
	let categories = $state<Category[] | null>(null);
	let error = $state('');
	let tableOpen = $state(false);

	listAccounts()
		.then((a) => (accounts = a))
		.catch((e) => (error = e.message));
	listCategories()
		.then((tree) => (categories = tree))
		.catch((e) => (error = e.message));

	let chosen = $derived(categories ? findCategory(categories, urlCategory) : null);
	let chosenId = $derived(chosen?.category.id ?? null);

	function choose(id: number | null, replace = false) {
		if (id === null) return;
		// eslint-disable-next-line svelte/prefer-svelte-reactivity -- local, non-reactive value
		const query = new URLSearchParams(page.url.search);
		query.set('category', String(id));
		goto(`?${query}`, { replace, reset: false });
	}

	// Without a known category in the URL: the largest expense category of the month
	$effect(() => {
		const tree = categories;
		if (!tree || chosenId !== null) return;
		const params = { month, account_id: accountId, history_months: 1 };
		let stale = false;
		api<Overview>('/overview', { params })
			.then((d) => d.expense_categories)
			.catch(() => [])
			.then((largest) => {
				if (!stale) choose(defaultCategory(tree, largest), true);
			});
		return () => (stale = true);
	});

	// The report together with what it was asked for, so a late answer is never shown for another choice
	let result = $state<{ key: string; account: string; report: CategoryReport } | null>(null);
	let key = $derived(`${chosenId}|${month}|${accountId}`);
	$effect(() => {
		const id = chosenId;
		const account = accountId;
		const requested = key;
		if (id === null) return;
		let stale = false;
		getCategoryReport(id, month, account)
			.then((report) => {
				if (stale) return;
				result = { key: requested, account, report };
				error = '';
			})
			.catch((e) => {
				if (stale) return;
				result = null;
				error = e.message;
			});
		return () => (stale = true);
	});

	// While the next answer is on its way the previous one stays, dimmed
	let report = $derived(result?.report);
	let shown = $derived(report && categories ? findCategory(categories, String(report.category_id)) : null);
	let income = $derived(shown ? categories![shown.index].kind === 'income' : false);
	let color = $derived(colorFor(shown?.index));
	let amountLabel = $derived(t(income ? 'reports.amountIncome' : 'reports.amountExpense'));
	let running = $derived(report?.months.find((m) => m.running));
	let comparison = $derived(report?.comparison);
	let difference = $derived(comparison ? change(comparison.current, comparison.previous) : null);
	let differenceText = $derived.by(() => {
		if (!difference) return '';
		if (difference.direction === 'same') return t('reports.same');
		const params = { amount: money(difference.difference), percent: percent(difference.ratio) };
		if (difference.ratio === null) return t(difference.direction === 'more' ? 'reports.more' : 'reports.less', params);
		return t(difference.direction === 'more' ? 'reports.morePercent' : 'reports.lessPercent', params);
	});
	let withPrevious = $derived(!!report && hasValues(report.months, 'previous'));
	let withBudget = $derived(!!report && hasValues(report.months, 'budget'));
	let negative = $derived(!!report?.months.some((m) => Number(m.amount) < 0));
	// Nothing in the shown months and nothing to compare with
	let empty = $derived(!!report && report.count === 0 && !report.months.some((m) => Number(m.previous) !== 0));
</script>

<svelte:head><title>{t('reports.tab')} · Budgie</title></svelte:head>

<OverviewHead {month}>
	{#snippet controls()}
		{#if accounts.length > 1}
			<Select options={accountOptions} bind:value={accountId} label={t('common.account')} />
		{/if}
	{/snippet}
</OverviewHead>

{#if error}<div class="error">{error}</div>{/if}

<section class="card" class:stale={result !== null && result.key !== key} aria-busy={result !== null && result.key !== key}>
	<div class="head">
		<h2>{t('reports.title')}</h2>
		{#if categories}
			<div class="choose">
				<CategorySelect {categories} value={chosenId} mains exclude="transfer" onchange={(id) => choose(id)} />
			</div>
		{/if}
	</div>

	{#if categories && defaultCategory(categories, []) === null}
		<p class="muted">{t('reports.noCategories')}</p>
	{:else if report && shown}
		<p class="small muted range">
			{t('reports.range', { from: monthLabel(report.months[0].month), to: monthLabel(report.month) })}
		</p>
		{#if empty}
			<p class="muted">{t('reports.empty')}</p>
		{:else}
			<div class="stats">
				<div>
					<span class="label">{t('reports.average')}</span>
					<strong>{money(report.average)}</strong>
					<span class="small muted">{t(report.average === null ? 'reports.noAverage' : 'reports.averageNote')}</span>
				</div>
				<div>
					<span class="label">{t('reports.comparison')}</span>
					{#if comparison}
						<span class="sentence">{differenceText}</span>
						<span class="small muted">
							{t('reports.compared', {
								count: comparison.months,
								current: money(comparison.current),
								previous: money(comparison.previous)
							})}
						</span>
					{:else}
						<span class="small muted">{t('reports.noComparison')}</span>
					{/if}
				</div>
			</div>

			<HistoryChart months={report.months} {color} {amountLabel} link={(m) => transactionsLink(report.category_id, m, result!.account)} />

			{#if running}<p class="small muted note">{t('reports.runningNote', { month: monthLabel(running.month) })}</p>{/if}
			{#if negative}<p class="small muted note">{t('reports.negativeNote')}</p>{/if}
			{#if report.budget_partial}<p class="small muted note">{t('reports.partial')}</p>{/if}

			<button type="button" class="secondary toggle" aria-expanded={tableOpen} onclick={() => (tableOpen = !tableOpen)}>
				{t(tableOpen ? 'reports.hideTable' : 'reports.showTable')}
			</button>
			{#if tableOpen}
				<div class="table">
					<table>
						<thead>
							<tr>
								<th scope="col">{t('reports.month')}</th>
								<th scope="col">{amountLabel}</th>
								{#if withPrevious}<th scope="col">{t('reports.previous')}</th>{/if}
								{#if withBudget}<th scope="col">{t('reports.budget')}</th>{/if}
							</tr>
						</thead>
						<tbody>
							{#each report.months as m (m.month)}
								<tr>
									<th scope="row">
										<a href={transactionsLink(report.category_id, m.month, result!.account)}>{monthLabel(m.month)}</a>
										{#if m.running}<span class="muted">({t('reports.running')})</span>{/if}
									</th>
									<td>{money(m.amount)}</td>
									{#if withPrevious}<td>{money(m.previous)}</td>{/if}
									{#if withBudget}<td>{money(m.budget)}</td>{/if}
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			{/if}
		{/if}
	{/if}
</section>

{#if report && shown && report.payees.length}
	<section class="card" class:stale={result !== null && result.key !== key}>
		<h2>{t(income ? 'reports.payeesIncome' : 'reports.payeesExpense')}</h2>
		<p class="small muted range">{t('reports.payeesRange')}</p>
		<ul>
			{#each report.payees as p (p.name)}
				{@const part = share(p.amount, report.payee_total)}
				<li>
					<svelte:element
						this={p.name ? 'a' : 'div'}
						class="payee"
						href={p.name ? transactionsLink(report.category_id, 'all', result!.account, p.name) : undefined}
					>
						<span class="line">
							<span class="name">{p.name || t(income ? 'reports.noPayer' : 'reports.noPayee')}</span>
							<strong>{money(p.amount)}</strong>
						</span>
						<span class="track" aria-hidden="true"><span style:width="{part * 100}%" style:background={color}></span></span>
						<span class="small muted">
							{t('transactions.count', { count: p.count })} · {t('reports.shareOf', { percent: percent(part) })}
						</span>
					</svelte:element>
				</li>
			{/each}
		</ul>
	</section>
{/if}

<style>
	.stale {
		opacity: 0.55;
	}
	.head {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 0.75rem;
	}
	.head h2 {
		margin: 0;
	}
	.choose {
		width: min(20rem, 100%);
		display: grid;
	}
	.range {
		margin: 0.5rem 0 1rem;
	}
	.stats {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(min(15rem, 100%), 1fr));
		gap: 0.75rem 2rem;
		margin-bottom: 1.25rem;
	}
	.stats > div {
		display: flex;
		flex-direction: column;
		gap: 0.15rem;
		min-width: 0;
	}
	.label {
		font-size: 0.8rem;
		font-weight: 550;
		color: var(--muted);
	}
	.stats strong {
		font-size: 1.45rem;
		font-weight: 700;
	}
	.sentence {
		font-size: 1.05rem;
		font-weight: 650;
	}
	.note {
		margin: 0.75rem 0 0;
	}
	.toggle {
		margin-top: 1rem;
	}
	.table {
		overflow-x: auto;
		margin-top: 0.75rem;
	}
	table {
		width: 100%;
		border-collapse: collapse;
		font-size: 0.82rem;
		font-variant-numeric: tabular-nums;
	}
	th,
	td {
		padding: 0.4rem 0.3rem;
		border-bottom: 1px solid var(--border);
		text-align: right;
	}
	th:first-child {
		text-align: left;
		padding-left: 0;
	}
	tbody th {
		color: var(--text);
		font-size: inherit;
		font-weight: 500;
		letter-spacing: normal;
		text-transform: none;
	}
	ul {
		list-style: none;
		margin: 0;
		padding: 0;
	}
	.payee {
		display: flex;
		flex-direction: column;
		gap: 0.3rem;
		padding: 0.55rem 0.5rem;
		margin: 0 -0.5rem;
		border-radius: 10px;
		color: var(--text);
		text-decoration: none;
	}
	a.payee:hover {
		background: var(--surface-2);
	}
	.line {
		display: flex;
		justify-content: space-between;
		gap: 0.75rem;
		font-variant-numeric: tabular-nums;
	}
	.name {
		min-width: 0;
		overflow-wrap: anywhere;
		font-weight: 600;
	}
	.track {
		height: 6px;
		border-radius: 99px;
		background: var(--surface-3);
		overflow: hidden;
	}
	.track span {
		display: block;
		height: 100%;
		border-radius: 99px;
	}
</style>
