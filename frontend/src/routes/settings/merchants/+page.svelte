<script lang="ts">
	import MerchantSettings from '#lib/MerchantSettings.svelte';
	import { PageHeader } from '#lib/ui/index.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
</script>

<svelte:head><title>{t('settings.sections.merchants')} · Budgie</title></svelte:head>

<PageHeader title={t('settings.sections.merchants')} backHref="/settings" backLabel={t('nav.settings')} />
<div class="narrow">
	<MerchantSettings bare />
</div>

<style>
	.narrow {
		max-width: 56rem;
	}
</style>
