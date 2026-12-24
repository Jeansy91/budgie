<script lang="ts">
	import { page } from '$app/state';
	import { listMerchants } from '#lib/api.ts';
	import MerchantReview from '#lib/merchants/MerchantReview.svelte';
	import { loadNavCounts } from '#lib/navCounts.svelte.ts';
	import { PageHeader } from '#lib/ui/index.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import type { MerchantAccount } from '#lib/types.ts';
	import CircleAlert from '@lucide/svelte/icons/circle-alert';

	let merchants = $state<MerchantAccount[]>([]);
	let loaded = $state(false);
	let error = $state('');

	let merchant = $derived(merchants.find((m) => String(m.id) === page.params.merchantId));

	listMerchants()
		.then((m) => (merchants = m))
		.catch((e) => (error = e.message))
		.finally(() => (loaded = true));
</script>

<svelte:head><title>{merchant ? t(`review.page.${merchant.kind}`) : t('review.title')} · Budgie</title></svelte:head>

{#if merchant}
	<PageHeader
		title={t(`review.page.${merchant.kind}`)}
		backHref="/transactions/review"
		backLabel={t('review.back')}
		subtitle={t(`review.page.${merchant.kind}Intro`)}
	/>
	<MerchantReview merchantId={merchant.id} kind={merchant.kind} onchange={loadNavCounts} />
{:else if loaded}
	<PageHeader title={t('review.title')} backHref="/transactions/review" backLabel={t('review.back')} />
	<div class="error"><CircleAlert size={18} /> <span class="break-anywhere">{error || t('review.notFound')}</span></div>
{/if}
