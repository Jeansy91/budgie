<!-- Tabs of "Buchungen": all bookings and what waits for a decision. -->
<script lang="ts">
	import { Tabs } from './ui';
	import { navCounts } from './navCounts.svelte';
	import { t } from './i18n/index.svelte';
</script>

<Tabs
	label={t('nav.transactions')}
	items={[
		{ href: '/transactions', label: t('reviewPage.tabAll') },
		{ href: '/transactions/review', label: t('reviewPage.tabReview'), count: navCounts.review }
	]}
/>
