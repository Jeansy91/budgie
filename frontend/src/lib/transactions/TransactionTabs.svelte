<!-- Tabs of "Buchungen": all bookings and what waits for a decision. -->
<script lang="ts">
	import { Tabs } from '#lib/ui/index.ts';
	import { navCounts } from '#lib/navCounts.svelte.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
</script>

<Tabs
	label={t('nav.transactions')}
	items={[
		{ href: '/transactions', label: t('reviewPage.tabAll') },
		{ href: '/transactions/review', label: t('reviewPage.tabReview'), count: navCounts.review }
	]}
/>
