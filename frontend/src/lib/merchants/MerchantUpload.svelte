<!--
	Upload dialog of a merchant account: the Amazon order export (ZIP as downloaded, or the order-history CSV)
	or the PayPal activity report (CSV, or a ZIP with it). Without an account it is created with the first upload.
-->
<script lang="ts">
	import { untrack } from 'svelte';
	import { AMAZON_EXPORT_URL, PAYPAL_ACTIVITY_URL, createMerchant, importMerchantOrders } from '#lib/api.ts';
	import { MERCHANT_NAMES } from '#lib/accounts/accounts.ts';
	import DropZone from '#lib/DropZone.svelte';
	import { importStats } from '#lib/merchants/merchants.ts';
	import { MiddleTruncate, Modal } from '#lib/ui/index.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import type { MerchantAccount, MerchantImportResult, MerchantKind } from '#lib/types.ts';
	import Check from '@lucide/svelte/icons/check';
	import CircleAlert from '@lucide/svelte/icons/circle-alert';
	import ExternalLink from '@lucide/svelte/icons/external-link';

	let {
		kind,
		merchant,
		onimported,
		onclose
	}: {
		kind: MerchantKind;
		merchant: MerchantAccount | null;
		onimported: () => void;
		onclose: () => void;
	} = $props();

	const exportUrl = $derived(kind === 'paypal' ? PAYPAL_ACTIVITY_URL : AMAZON_EXPORT_URL);
	let merchantId = $state(untrack(() => merchant?.id ?? null));
	let busy = $state(false);
	let error = $state('');
	let result = $state<{ name: string; data: MerchantImportResult } | null>(null);
	const stats = $derived(result ? importStats(result.data) : []);

	async function upload(files: File[]) {
		const [file] = files;
		busy = true;
		result = null;
		error = '';
		try {
			if (merchantId === null) {
				// First upload: the merchant account is created on the way
				merchantId = (await createMerchant({ kind })).id;
			}
			result = { name: file.name, data: await importMerchantOrders(merchantId, file) };
		} catch (e) {
			error = `${file.name}: ${(e as Error).message}`;
		} finally {
			busy = false;
			onimported();
		}
	}
</script>

<Modal
	open
	title={t(`${kind}.title`)}
	subtitle={merchant && merchant.name !== MERCHANT_NAMES[kind] ? merchant.name : undefined}
	width="36rem"
	closable={!busy}
	{onclose}
>
	<div class="upload">
		<p class="muted small">{t(`${kind}.intro`)}</p>
		<div class="help">
			<strong class="small">{t(`${kind}.stepsTitle`)}</strong>
			<ol>
				<li>{t(`${kind}.step1`)}</li>
				<li>{t(`${kind}.step2`)}</li>
				<li>{t(`${kind}.step3`)}</li>
			</ol>
			<a class="ext" href={exportUrl} target="_blank" rel="noopener noreferrer">
				{t(`${kind}.openLink`)}
				<ExternalLink size={14} />
			</a>
		</div>

		{#if error}
			<div class="error" role="alert"><CircleAlert size={18} /> <span>{error}</span></div>
		{/if}

		<DropZone
			title={busy ? t('merchantImport.importing') : t(`${kind}.drop`)}
			hint={t('import.orClick')}
			accept=".zip,.csv,application/zip,text/csv"
			{busy}
			onfiles={upload}
		/>

		{#if result}
			<div class="result" aria-live="polite">
				<span class="ok-icon"><Check size={18} /></span>
				<div class="info">
					<strong class="file"><MiddleTruncate text={result.name} /></strong>
					<div class="stats">
						{#each stats as s (s.key)}
							<span><b>{s.count}</b> {t(`${kind}.stat.${s.key}`, { count: s.count })}</span>
						{/each}
					</div>
				</div>
				<a class="go" href="/transactions?month=all">{t('merchantImport.toTransactions')} →</a>
			</div>
		{/if}
	</div>
	{#snippet footer()}
		<button type="button" class="secondary" onclick={onclose} disabled={busy}>{t('common.close')}</button>
	{/snippet}
</Modal>

<style>
	.upload {
		display: flex;
		flex-direction: column;
		gap: 0.85rem;
	}
	.upload p,
	.error {
		margin: 0;
	}
	.help {
		padding: 0.75rem 1rem;
		border-radius: var(--radius-sm);
		background: var(--surface-2);
	}
	ol {
		margin: 0.4rem 0 0.6rem;
		padding-left: 1.2rem;
		display: grid;
		gap: 0.25rem;
		font-size: 0.88rem;
		color: var(--muted);
	}
	.ext {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		font-size: 0.88rem;
		font-weight: 600;
	}
	.result {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem 0.75rem;
		padding: 0.65rem 0.75rem;
		border-radius: var(--radius-sm);
		background: var(--surface-2);
	}
	.info {
		flex: 1 1 10rem;
		min-width: 0;
	}
	.file {
		display: block;
	}
	.go {
		flex: none;
		white-space: nowrap;
		margin-left: auto;
		font-size: 0.9rem;
	}
	.ok-icon {
		display: grid;
		place-items: center;
		width: 2rem;
		height: 2rem;
		flex: none;
		border-radius: 999px;
		background: var(--accent-soft);
		color: var(--accent-strong);
	}
	.stats {
		display: flex;
		flex-wrap: wrap;
		gap: 0.2rem 1rem;
		font-size: 0.85rem;
		color: var(--muted);
		margin-top: 0.2rem;
	}
	.stats b {
		color: var(--text);
	}
</style>
