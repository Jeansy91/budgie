<script lang="ts">
	import { Tabs } from '#lib/ui/index.ts';
	import { t } from '#lib/i18n/index.svelte.ts';

	let { children } = $props();

	let tabs = $derived([
		{ href: '/categories', label: t('nav.categories') },
		{ href: '/categories/rules', label: t('nav.rules') },
		{ href: '/categories/automation', label: t('automation.tab') }
	]);
</script>

<div class="page-head">
	<div>
		<h1>{t('nav.categories')}</h1>
		<p>{t('automation.areaIntro')}</p>
	</div>
</div>
<Tabs label={t('automation.tabsLabel')} items={tabs} />

{@render children()}
