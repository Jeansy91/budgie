<!--
	Categories by month for one year. Main categories open to show their subcategories. The category column
	stays in place while the table scrolls sideways within its card.
-->
<script lang="ts">
	import { colorFor } from '#lib/colors.ts';
	import { money, monthLabel, monthShortLabel, percent } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import { change, changeSentence, transactionsLink } from '#lib/reports/reports.ts';
	import { heat, wholeEuros } from '#lib/reports/year.ts';
	import type { YearAmounts, YearCategory, YearReport } from '#lib/types.ts';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';

	let {
		report,
		accountId,
		colorIndex,
		historyLink
	}: {
		report: YearReport;
		/** The account the report was asked for, '' for all */
		accountId: string;
		/** Position of each main category in the category tree, for its colour */
		colorIndex: Map<number, number>;
		historyLink: (categoryId: number) => string;
	} = $props();

	let open = $state<Record<number, boolean>>({});
	let compared = $derived(report.compared !== null);
	let sections = $derived([
		{ label: t('overview.expenses'), rows: report.expense_categories, sumLabel: t('reports.totalExpenses'), sum: report.expenses },
		{ label: t('overview.income'), rows: report.income_categories, sumLabel: t('reports.totalIncome'), sum: report.income }
	]);

	/** The change in the compared months, null when there is nothing on either side. */
	function difference(row: YearAmounts) {
		const { compared_current: now, compared_previous: before } = row;
		if (now === null || before === null || (Number(now) === 0 && Number(before) === 0)) return null;
		const result = change(now, before);
		const sign = result.direction === 'more' ? '+' : result.direction === 'less' ? '−' : '±';
		return {
			amount: `${sign}${wholeEuros(result.difference)} €`,
			percent: result.ratio === null || result.direction === 'same' ? '' : `${sign}${percent(result.ratio)}`,
			sentence: changeSentence(result),
			title: `${changeSentence(result)}\n${t('reports.insteadOf', { current: money(now), previous: money(before) })}`
		};
	}
</script>

{#snippet figures(row: YearAmounts, name: string, categoryId: number | null, color: string | null)}
	{#each row.amounts as amount, i (i)}
		{@const month = report.months[i].month}
		{@const tint = color ? heat(amount, row.amounts) : 0}
		<td
			class:running={report.months[i].running}
			style:background={tint ? `color-mix(in srgb, ${color} ${tint}%, var(--surface))` : undefined}
		>
			{#if amount === null || Number(amount) === 0}
				<span class="empty" title={amount === null ? t('reports.noData') : money(amount)}>
					<span aria-hidden="true">–</span>
					<span class="sr-only">{amount === null ? t('reports.noData') : money(amount)}</span>
				</span>
			{:else if categoryId !== null}
				<a
					class="value"
					href={transactionsLink(categoryId, month, accountId)}
					title={money(amount)}
					aria-label={`${money(amount)}, ${name}, ${monthLabel(month)}`}
				>
					{wholeEuros(amount)}
				</a>
			{:else}
				<span class="value" title={money(amount)}>
					<span aria-hidden="true">{wholeEuros(amount)}</span>
					<span class="sr-only">{money(amount)}</span>
				</span>
			{/if}
		</td>
	{/each}
	<td class="total" title={money(row.total)}>
		<span aria-hidden="true">{wholeEuros(row.total)} €</span>
		<span class="sr-only">{money(row.total)}</span>
	</td>
	{#if compared}
		{@const d = difference(row)}
		<td class="change" title={d?.title}>
			{#if d}
				<span aria-hidden="true">{d.amount}</span>
				{#if d.percent}<span class="ratio" aria-hidden="true">{d.percent}</span>{/if}
				<span class="sr-only">{d.sentence}</span>
			{:else}
				<span class="empty">–</span>
			{/if}
		</td>
	{/if}
{/snippet}

{#snippet category(row: YearCategory, color: string, sub: boolean)}
	<tr class:sub>
		<th scope="row" class="name">
			<div class="label">
				{#if row.children.length}
					<button
						type="button"
						class="ghost expand"
						aria-expanded={!!open[row.category_id!]}
						aria-label={t('reports.subcategories', { name: row.name })}
						onclick={() => (open[row.category_id!] = !open[row.category_id!])}
					>
						<ChevronRight size={16} />
					</button>
				{:else}
					<span class="expand" aria-hidden="true"></span>
				{/if}
				{#if !sub}<span class="dot" style:background={color}></span>{/if}
				<span class="text">
					{#if row.category_id !== null}
						<a href={historyLink(row.category_id)}>{row.name}</a>
					{:else}
						<span>{row.name}</span>
					{/if}
					<span class="name-total" aria-hidden="true">{wholeEuros(row.total)} €</span>
				</span>
			</div>
		</th>
		{@render figures(row, row.name, row.category_id, color)}
	</tr>
{/snippet}

{#snippet summary(label: string, row: YearAmounts, net: boolean)}
	<tr class="sum" class:net>
		<th scope="row" class="name">
			<div class="label">
				<span class="expand" aria-hidden="true"></span>
				<span class="text">
					<span>{label}</span>
					<span class="name-total" aria-hidden="true">{wholeEuros(row.total)} €</span>
				</span>
			</div>
		</th>
		{@render figures(row, label, null, null)}
	</tr>
{/snippet}

<!-- svelte-ignore a11y_no_noninteractive_tabindex (scrollable with the keyboard) -->
<div class="scroll" role="region" aria-label={t('reports.yearTitle')} tabindex="0">
	<table>
		<thead>
			<tr>
				<th scope="col" class="name">{t('reports.category')}</th>
				{#each report.months as m (m.month)}
					<th scope="col" class:running={m.running} title={monthLabel(m.month)}>
						{monthShortLabel(m.month)}
						{#if m.running}<span class="note">{t('reports.running')}</span>{/if}
					</th>
				{/each}
				<th scope="col">{t('reports.total')}</th>
				{#if compared}<th scope="col">{t('reports.change')}</th>{/if}
			</tr>
		</thead>
		{#each sections as section (section.label)}
			<tbody>
				<tr class="section">
					<th scope="rowgroup" class="name">{section.label}</th>
					<td colspan={compared ? 14 : 13}></td>
				</tr>
				{#each section.rows as row (row.category_id ?? 'none')}
					{@const color = colorFor(row.category_id === null ? undefined : colorIndex.get(row.category_id))}
					{@render category(row, color, false)}
					{#if row.category_id !== null && open[row.category_id]}
						{#each row.children as child (child.category_id)}
							{@render category(child, color, true)}
						{/each}
					{/if}
				{/each}
				{@render summary(section.sumLabel, section.sum, false)}
			</tbody>
		{/each}
		<tbody>
			{@render summary(t('reports.net'), report.net, true)}
		</tbody>
	</table>
</div>

<style>
	.scroll {
		/* Keeps the hidden texts inside the scroll area, so they cannot widen the page */
		position: relative;
		overflow-x: auto;
		/* A focused cell is not left behind the fixed column */
		scroll-padding-left: 12rem;
		border-radius: 6px;
	}
	.scroll:focus-visible {
		outline: none;
		box-shadow: var(--ring);
	}
	table {
		/* Collapsed borders would not stay with the fixed column */
		border-collapse: separate;
		border-spacing: 0;
		font-size: 0.8rem;
		font-variant-numeric: tabular-nums;
	}
	th,
	td {
		padding: 0.25rem 0.25rem;
		text-align: right;
		white-space: nowrap;
		border-bottom: 1px solid var(--border);
	}
	thead th {
		color: var(--muted);
		letter-spacing: normal;
		text-transform: none;
		font-size: 0.75rem;
		vertical-align: bottom;
	}
	.note {
		display: block;
		font-size: 0.65rem;
		font-weight: 500;
	}
	.running {
		border-left: 1px dashed var(--muted);
		border-right: 1px dashed var(--muted);
	}
	.name {
		position: sticky;
		left: 0;
		z-index: 1;
		background: var(--surface);
		text-align: left;
		white-space: normal;
		width: 11rem;
		min-width: 11rem;
		max-width: 11rem;
		padding-left: 0;
		border-right: 1px solid var(--border);
	}
	tbody th {
		color: var(--text);
		font-size: inherit;
		font-weight: 600;
		letter-spacing: normal;
		text-transform: none;
	}
	.label {
		display: flex;
		align-items: center;
		gap: 0.3rem;
	}
	.expand {
		flex: none;
		width: 1.5rem;
		height: 1.75rem;
		padding: 0;
	}
	.expand :global(svg) {
		transition: transform 0.15s;
	}
	.expand[aria-expanded='true'] :global(svg) {
		transform: rotate(90deg);
	}
	.text {
		min-width: 0;
		overflow-wrap: anywhere;
	}
	.name a {
		color: var(--text);
		text-decoration: none;
		border-radius: 4px;
	}
	.name a:hover {
		color: var(--accent-strong);
		text-decoration: underline;
	}
	.name-total {
		display: none;
		font-weight: 500;
		font-size: 0.75rem;
		color: var(--muted);
	}
	.sub .name {
		font-weight: 450;
	}
	.sub .label {
		padding-left: 0.9rem;
	}
	td {
		min-width: 2.9rem;
	}
	.value {
		display: block;
		padding: 0.3rem 0.1rem;
		border-radius: 4px;
		color: var(--text);
		text-decoration: none;
	}
	a.value:hover {
		text-decoration: underline;
	}
	a.value:focus-visible {
		box-shadow: inset 0 0 0 2px var(--accent);
	}
	.empty {
		color: var(--muted);
	}
	.total {
		font-weight: 700;
		padding-left: 0.5rem;
	}
	.change span:not(.sr-only) {
		display: block;
	}
	.change {
		padding-left: 0.5rem;
		padding-right: 0;
	}
	.ratio {
		font-size: 0.72rem;
		color: var(--muted);
	}
	.section th,
	.section td {
		padding-top: 1rem;
		font-size: 0.72rem;
		text-transform: uppercase;
		letter-spacing: 0.06em;
		color: var(--muted);
	}
	.sum th,
	.sum td {
		background: var(--surface-2);
		font-weight: 700;
		padding-block: 0.5rem;
	}
	/* Muted text is too faint on the shaded rows */
	.sum .empty,
	.sum .ratio,
	.sum .name-total {
		color: var(--text);
	}
	.net th,
	.net td {
		border-top: 2px solid var(--border);
	}
	@media (max-width: 600px) {
		.name {
			width: 8.5rem;
			min-width: 8.5rem;
			max-width: 8.5rem;
		}
		.name-total {
			display: block;
		}
		.scroll {
			scroll-padding-left: 9rem;
		}
		/* Subcategories keep a small indent, their names need the room */
		.sub .label {
			padding-left: 0;
		}
		.sub .expand {
			width: 0.9rem;
		}
		.dot {
			display: none;
		}
	}
</style>
