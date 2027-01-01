<!--
	Twelve months as columns: a bar per month, the year before as a line on each bar and the
	budget as a dashed step line. Each month is a link to its transactions.
-->
<script lang="ts">
	import { money, monthLabel, monthShortLabel, number } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import { hasValues, height, niceScale, stepPath } from '#lib/reports/reports.ts';
	import type { CategoryReportMonth } from '#lib/types.ts';

	let {
		months,
		color,
		amountLabel,
		link
	}: {
		months: CategoryReportMonth[];
		color: string;
		/** What the bars show: expenses or income */
		amountLabel: string;
		link: (month: string) => string;
	} = $props();

	let scale = $derived(niceScale(months.flatMap((m) => [m.amount, m.previous, m.budget])));
	let withPrevious = $derived(hasValues(months, 'previous'));
	let withBudget = $derived(hasValues(months, 'budget'));
	let budgetLine = $derived(
		stepPath(
			months.map((m) => m.budget),
			scale.max
		)
	);

	let active = $state<number | null>(null);
	let tip = $derived(active === null ? undefined : months[active]);

	// Only steps such as 2.50 need decimals
	let decimals = $derived(scale.ticks.every(Number.isInteger) ? 0 : 2);
	const tickLabel = (value: number) =>
		number(value, {
			style: 'currency',
			currency: 'EUR',
			notation: value >= 10000 ? 'compact' : 'standard',
			minimumFractionDigits: 0,
			maximumFractionDigits: value >= 10000 ? 2 : decimals
		});
	const value = (v: string | null) => (v === null ? t('reports.noData') : money(v));
	const describe = (m: CategoryReportMonth) =>
		[
			`${monthLabel(m.month)}${m.running ? ` (${t('reports.running')})` : ''}`,
			`${amountLabel} ${value(m.amount)}`,
			withPrevious ? `${t('reports.previous')} ${value(m.previous)}` : '',
			m.budget === null ? '' : `${t('reports.budget')} ${money(m.budget)}`
		]
			.filter(Boolean)
			.join(', ');
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && (active = null)} />

<div class="legend small muted">
	<span><span class="key swatch" style:background={color}></span>{amountLabel}</span>
	{#if withPrevious}<span><span class="key line"></span>{t('reports.previous')}</span>{/if}
	{#if withBudget}<span><span class="key dashed"></span>{t('reports.budget')}</span>{/if}
</div>

<div class="chart" role="group" aria-label={t('reports.chart')}>
	<div class="axis" aria-hidden="true">
		{#each scale.ticks as tick (tick)}
			<span style:bottom="{height(tick, scale.max)}%">{tickLabel(tick)}</span>
		{/each}
	</div>
	<div class="plot" role="presentation" onpointerleave={() => (active = null)}>
		{#each scale.ticks as tick (tick)}
			<span class="grid" style:bottom="{height(tick, scale.max)}%"></span>
		{/each}
		<div class="columns">
			{#each months as m, i (m.month)}
				<a
					href={link(m.month)}
					class:active={active === i}
					aria-label={describe(m)}
					onpointerenter={() => (active = i)}
					onfocus={() => (active = i)}
					onblur={() => (active = null)}
				>
					{#if Number(m.amount) > 0}
						<span class="bar" class:running={m.running} style:height="{height(m.amount, scale.max)}%" style:--color={color}></span>
					{/if}
					{#if m.previous !== null}
						<span class="previous" style:bottom="{height(m.previous, scale.max)}%"></span>
					{/if}
				</a>
			{/each}
		</div>
		{#if budgetLine}
			<svg viewBox="0 0 {months.length} 100" preserveAspectRatio="none" aria-hidden="true">
				<!-- A surface-coloured edge keeps the line legible where it crosses a bar -->
				<path class="halo" d={budgetLine} />
				<path d={budgetLine} />
			</svg>
		{/if}
		{#if tip && active !== null}
			{@const position = ((active + 0.5) / months.length) * 100}
			<!-- Shifted by its own width as far as the month is to the right, so it stays inside the plot -->
			<div class="tooltip" aria-hidden="true" style:left="{position}%" style:transform="translateX(-{position}%)">
				<span class="muted">{monthLabel(tip.month)}{tip.running ? ` · ${t('reports.running')}` : ''}</span>
				<span><strong>{value(tip.amount)}</strong> {amountLabel}</span>
				{#if withPrevious}<span><strong>{value(tip.previous)}</strong> {t('reports.previous')}</span>{/if}
				{#if tip.budget !== null}<span><strong>{money(tip.budget)}</strong> {t('reports.budget')}</span>{/if}
			</div>
		{/if}
	</div>
	<div class="months" aria-hidden="true">
		{#each months as m (m.month)}
			<span class:running={m.running}>
				<span class="long">{monthShortLabel(m.month)}</span>
				<span class="short">{monthShortLabel(m.month).slice(0, 1)}</span>
			</span>
		{/each}
	</div>
</div>

<style>
	.legend {
		display: flex;
		flex-wrap: wrap;
		gap: 0.4rem 1rem;
		margin-bottom: 0.9rem;
	}
	.legend > span {
		display: flex;
		align-items: center;
		gap: 0.4rem;
	}
	.key {
		width: 14px;
		flex: none;
	}
	.key.swatch {
		width: 10px;
		height: 10px;
		border-radius: 3px 3px 0 0;
	}
	.key.line {
		border-top: 2px solid var(--text);
	}
	.key.dashed {
		border-top: 2px dashed var(--muted);
	}
	.chart {
		display: grid;
		grid-template-columns: 3.4rem minmax(0, 1fr);
		column-gap: 0.4rem;
	}
	.axis,
	.plot {
		position: relative;
		height: 220px;
	}
	.axis {
		font-size: 0.7rem;
		color: var(--muted);
		font-variant-numeric: tabular-nums;
	}
	.axis span {
		position: absolute;
		right: 0;
		transform: translateY(50%);
		white-space: nowrap;
	}
	.grid {
		position: absolute;
		left: 0;
		right: 0;
		border-top: 1px solid var(--border);
		/* Centred on its value */
		transform: translateY(50%);
	}
	.columns {
		position: absolute;
		inset: 0;
		display: flex;
	}
	a {
		position: relative;
		flex: 1 1 0;
		min-width: 0;
		border-radius: 6px 6px 0 0;
	}
	a.active {
		background: color-mix(in srgb, var(--text) 6%, transparent);
	}
	a:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: -2px;
	}
	.bar {
		position: absolute;
		bottom: 0;
		left: 50%;
		width: min(60%, 22px);
		min-height: 2px;
		transform: translateX(-50%);
		border-radius: 4px 4px 0 0;
		background: var(--color);
	}
	/* Striped: the month is not finished */
	.bar.running {
		background: repeating-linear-gradient(45deg, var(--color) 0 3px, color-mix(in srgb, var(--color) 30%, transparent) 3px 6px);
	}
	.previous {
		position: absolute;
		/* Above the budget line, whose edge would cover it at a similar height */
		z-index: 1;
		left: 50%;
		width: min(80%, 30px);
		height: 2px;
		transform: translate(-50%, 50%);
		background: var(--text);
		box-shadow: 0 0 0 1px var(--surface);
	}
	svg {
		position: absolute;
		inset: 0;
		width: 100%;
		height: 100%;
		overflow: visible;
		pointer-events: none;
	}
	path {
		fill: none;
		stroke: var(--muted);
		stroke-width: 1.5px;
		stroke-dasharray: 6 4;
		vector-effect: non-scaling-stroke;
	}
	.halo {
		stroke: var(--surface);
		stroke-width: 3.5px;
	}
	.tooltip {
		position: absolute;
		top: 0;
		z-index: 1;
		display: flex;
		flex-direction: column;
		gap: 0.15rem;
		padding: 0.5rem 0.7rem;
		background: var(--surface);
		border: 1px solid var(--border);
		border-radius: 10px;
		box-shadow: var(--shadow-lg);
		font-size: 0.8rem;
		white-space: nowrap;
		pointer-events: none;
	}
	.months {
		grid-column: 2;
		display: flex;
		font-size: 0.72rem;
		color: var(--muted);
		padding-top: 0.4rem;
	}
	.months > span {
		flex: 1 1 0;
		min-width: 0;
		text-align: center;
		white-space: nowrap;
	}
	.months .running {
		font-weight: 700;
		color: var(--text);
		text-decoration: underline dotted;
	}
	.short {
		display: none;
	}
	@media (max-width: 600px) {
		.chart {
			grid-template-columns: 2.9rem minmax(0, 1fr);
		}
		.long {
			display: none;
		}
		.short {
			display: inline;
		}
	}
</style>
