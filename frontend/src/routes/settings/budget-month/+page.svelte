<script lang="ts">
	import BudgetMonthSettings from '#lib/BudgetMonthSettings.svelte';
	import { PageHeader } from '#lib/ui/index.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
</script>

<svelte:head><title>{t('settings.sections.budgetMonth')} · Budgie</title></svelte:head>

<PageHeader title={t('settings.sections.budgetMonth')} backHref="/settings" backLabel={t('nav.settings')} />
<div class="narrow">
	<BudgetMonthSettings bare />
</div>

<style>
	.narrow {
		max-width: 56rem;
	}
</style>
