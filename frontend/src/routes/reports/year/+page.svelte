<script lang="ts">
	import { page } from '$app/state';
	import { getYearReport, listAccounts, listCategories } from '#lib/api.ts';
	import { currentMonth, dateFormat, money } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import OverviewHead from '#lib/overview/OverviewHead.svelte';
	import ReportViews from '#lib/reports/ReportViews.svelte';
	import YearTable from '#lib/reports/YearTable.svelte';
	import { change, changeSentence } from '#lib/reports/reports.ts';
	import { historyMonth } from '#lib/reports/year.ts';
	import type { Account, YearReport, YearSum } from '#lib/types.ts';
	import { Select, type SelectOption } from '#lib/ui/index.ts';

	let month = $derived(page.url.searchParams.get('month') ?? currentMonth());
	let year = $derived(Number(month.slice(0, 4)));
	let accountId = $state('');
	let accounts = $state<Account[]>([]);
	let accountOptions = $derived<SelectOption<string>[]>([
		{ value: '', label: t('transactions.allAccounts') },
		...accounts.map((a) => ({ value: String(a.id), label: a.name, hint: a.iban ? '…' + a.iban.slice(-4) : undefined }))
	]);
	let colorIndex = $state(new Map<number, number>());
	let error = $state('');

	listAccounts()
		.then((a) => (accounts = a))
		.catch((e) => (error = e.message));
	listCategories()
		.then((tree) => (colorIndex = new Map(tree.map((c, i) => [c.id, i]))))
		.catch((e) => (error = e.message));

	// The report together with what it was asked for, so a late answer is never shown for another choice
	let result = $state<{ key: string; account: string; report: YearReport } | null>(null);
	let key = $derived(`${year}|${accountId}`);
	$effect(() => {
		const asked = year;
		const account = accountId;
		const requested = key;
		let stale = false;
		getYearReport(asked, account)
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
	let tiles = $derived(
		report
			? [
					{ label: t('overview.income'), sum: report.income },
					{ label: t('overview.expenses'), sum: report.expenses },
					{ label: t('reports.net'), sum: report.net }
				]
			: []
	);
	const monthName = (ym: string) => dateFormat({ month: 'long' }).format(new Date(Number(ym.slice(0, 4)), Number(ym.slice(5)) - 1, 1, 12));
	let comparedText = $derived.by(() => {
		if (!report) return '';
		// As a string: a number would get a thousands separator
		const before = String(report.year - 1);
		const c = report.compared;
		if (!c) return t(report.expenses.previous_total === null ? 'reports.noYearBefore' : 'reports.noComparedMonth', { year: before });
		return t(c.months === 1 ? 'reports.comparedOne' : 'reports.comparedMany', {
			count: c.months,
			first: monthName(c.first),
			last: monthName(c.last),
			year: before
		});
	});
	let running = $derived(report?.months.find((m) => m.running));

	const sentence = (sum: YearSum) =>
		sum.compared_current === null ? '' : changeSentence(change(sum.compared_current, sum.compared_previous!));
	const historyLink = (categoryId: number) =>
		`/reports?${new URLSearchParams({ category: String(categoryId), month: historyMonth(report!.year, currentMonth(), month) })}`;
</script>

<svelte:head><title>{t('reports.tab')} · Budgie</title></svelte:head>

<OverviewHead {month} unit="year">
	{#snippet controls()}
		{#if accounts.length > 1}
			<Select options={accountOptions} bind:value={accountId} label={t('common.account')} />
		{/if}
	{/snippet}
</OverviewHead>
<ReportViews {month} />

{#if error}<div class="error">{error}</div>{/if}

{#if report}
	<div class:stale={result!.key !== key} aria-busy={result!.key !== key}>
		{#if !report.has_data}
			<section class="card"><p class="muted empty">{t('reports.yearEmpty', { year: String(report.year) })}</p></section>
		{:else}
			<section class="tiles">
				{#each tiles as tile (tile.label)}
					<div class="card tile">
						<h2>{tile.label}</h2>
						<strong>{money(tile.sum.total)}</strong>
						<span class="small muted">
							{tile.sum.average === null ? t('reports.noAverage') : t('reports.perMonth', { amount: money(tile.sum.average) })}
						</span>
						{#if tile.sum.compared_current !== null}
							<span class="sentence">{sentence(tile.sum)}</span>
							<span class="small muted">
								{t('reports.insteadOf', {
									current: money(tile.sum.compared_current),
									previous: money(tile.sum.compared_previous)
								})}
							</span>
						{/if}
					</div>
				{/each}
			</section>
			<p class="small muted note">{comparedText}</p>

			<section class="card">
				<h2>{t('reports.yearTitle')}</h2>
				<p class="small muted">{t('reports.yearNote')}</p>
				<YearTable {report} accountId={result!.account} {colorIndex} {historyLink} />
				{#if running}
					<p class="small muted note">{t('reports.runningNote', { month: monthName(running.month) })}</p>
				{/if}
			</section>
		{/if}
	</div>
{/if}

<style>
	.stale {
		opacity: 0.55;
	}
	.empty {
		margin: 0;
	}
	.tiles {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(min(15rem, 100%), 1fr));
		gap: 1rem;
		margin-bottom: 0.75rem;
	}
	.tile {
		display: flex;
		flex-direction: column;
		gap: 0.2rem;
		margin: 0;
		min-width: 0;
	}
	.tile h2 {
		margin: 0;
		font-size: 0.8rem;
		font-weight: 550;
		color: var(--muted);
	}
	.tile strong {
		font-size: 1.45rem;
		font-weight: 700;
		font-variant-numeric: tabular-nums;
	}
	.sentence {
		margin-top: 0.5rem;
		font-weight: 650;
	}
	.note {
		margin: 0.75rem 0 1rem;
	}
</style>
