<!-- The views of the "Auswertungen" tab. The month in the URL stays when switching. -->
<script lang="ts">
	import { page } from '$app/state';
	import { t } from '#lib/i18n/index.svelte.ts';
	import Tabs from '#lib/ui/Tabs.svelte';

	let { month }: { month: string } = $props();

	let query = $derived(page.url.searchParams.has('month') ? `?month=${month}` : '');
	let items = $derived([
		{ href: `/reports${query}`, label: t('reports.historyView') },
		{ href: `/reports/year${query}`, label: t('reports.yearView') },
		{ href: `/reports/fixed${query}`, label: t('reports.fixedView') }
	]);
</script>

<Tabs small label={t('reports.viewsLabel')} {items} />
