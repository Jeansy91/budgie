<script lang="ts">
	import TransferSettings from '#lib/TransferSettings.svelte';
	import { PageHeader } from '#lib/ui/index.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
</script>

<svelte:head><title>{t('settings.sections.transfers')} · Budgie</title></svelte:head>

<PageHeader title={t('settings.sections.transfers')} backHref="/settings" backLabel={t('nav.settings')} />
<div class="narrow">
	<TransferSettings bare />
</div>

<style>
	.narrow {
		max-width: 56rem;
	}
</style>
