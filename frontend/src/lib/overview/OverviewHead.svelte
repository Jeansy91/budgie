<!--
	Head of the overview pages: the month (or its year) as title, the switcher and the tabs
	"Monat", "Budgets" and "Auswertungen". The month is part of the URL and stays when switching.
-->
<script lang="ts" module>
	import { goto } from '$app/navigation';
	import { page } from '$app/state';

	/** Shows another month on the current overview page; other choices in the URL stay. */
	export const goToMonth = (month: string) => {
		// eslint-disable-next-line svelte/prefer-svelte-reactivity -- local, non-reactive value
		const query = new URLSearchParams(page.url.search);
		query.set('month', month);
		return goto(`${page.url.pathname}?${query}`, { reset: false });
	};
</script>

<script lang="ts">
	import type { Snippet } from 'svelte';
	import { currentMonth, monthLabel, shiftMonth } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import { isUnder } from '#lib/paths.ts';
	import Tabs from '#lib/ui/Tabs.svelte';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';

	let {
		month,
		unit = 'month',
		controls
	}: {
		month: string;
		/** What the page shows and the arrows move by; 'year' shows the year of the month */
		unit?: 'month' | 'year';
		/** Further controls in front of the month switcher */
		controls?: Snippet;
	} = $props();

	let step = $derived(unit === 'year' ? 12 : 1);
	let query = $derived(page.url.searchParams.has('month') ? `?month=${month}` : '');
	let tabs = $derived([
		{ href: `/${query}`, label: t('budgets.monthTab') },
		{ href: `/budgets${query}`, label: t('budgets.tab') },
		{ href: `/reports${query}`, label: t('reports.tab'), active: isUnder(page.url.pathname, '/reports') }
	]);
</script>

<div class="page-head">
	<div>
		<span class="eyebrow">{t(unit === 'year' ? 'overview.eyebrowYear' : 'overview.eyebrow')}</span>
		<h1>{unit === 'year' ? month.slice(0, 4) : monthLabel(month)}</h1>
	</div>
	<div class="controls">
		{@render controls?.()}
		<div class="switch">
			<button
				class="ghost icon"
				onclick={() => goToMonth(shiftMonth(month, -step))}
				aria-label={t(unit === 'year' ? 'ui.month.prevYear' : 'ui.date.prevMonth')}
			>
				<ChevronLeft size={18} />
			</button>
			<button class="ghost today" onclick={() => goToMonth(currentMonth())} disabled={month === currentMonth()}>
				{t('ui.date.today')}
			</button>
			<button
				class="ghost icon"
				onclick={() => goToMonth(shiftMonth(month, step))}
				aria-label={t(unit === 'year' ? 'ui.month.nextYear' : 'ui.date.nextMonth')}
			>
				<ChevronRight size={18} />
			</button>
		</div>
	</div>
</div>
<Tabs label={t('budgets.tabsLabel')} items={tabs} />

<style>
	.controls {
		display: flex;
		gap: 0.6rem;
		align-items: center;
	}
	.controls :global(.select-trigger:not(.open):not(:focus-visible)) {
		background: var(--surface);
		border-color: var(--border);
		border-radius: 999px;
		padding-left: 1rem;
		box-shadow: var(--shadow);
	}
	.switch {
		display: flex;
		align-items: center;
		background: var(--surface);
		border: 1px solid var(--border);
		border-radius: 999px;
		padding: 0.2rem;
		box-shadow: var(--shadow);
	}
	.today {
		font-size: 0.85rem;
	}
</style>
