<script lang="ts">
	import { AMAZON_EXPORT_URL, PAYPAL_ACTIVITY_URL, createMerchant, getMerchantReview, importMerchantOrders, listMerchants } from './api';
	import { importStats } from './merchants';
	import { MiddleTruncate, Select, type SelectOption } from './ui';
	import { t } from './i18n/index.svelte';
	import type { MerchantAccount, MerchantImportResult, MerchantKind } from './types';
	import Upload from '@lucide/svelte/icons/upload';
	import Check from '@lucide/svelte/icons/check';
	import CircleAlert from '@lucide/svelte/icons/circle-alert';
	import ListChecks from '@lucide/svelte/icons/list-checks';
	import ExternalLink from '@lucide/svelte/icons/external-link';

	/**
	 * Upload for a merchant account kind: the Amazon order export (ZIP as downloaded, or the order-history CSV)
	 * or the PayPal activity report (CSV, or a ZIP with it). The account is created with the first upload.
	 */
	let { kind }: { kind: MerchantKind } = $props();
	const exportUrl = $derived(kind === 'paypal' ? PAYPAL_ACTIVITY_URL : AMAZON_EXPORT_URL);

	let merchants = $state<MerchantAccount[]>([]);
	let loaded = $state(false);
	let merchantId = $state('');
	let busy = $state(false);
	let dragging = $state(false);
	let error = $state('');
	let result = $state<{ name: string; data: MerchantImportResult } | null>(null);
	let input = $state<HTMLInputElement>();
	// Open matches of the selected account: a compact card links to the review page
	let openCounts = $state<{ suggestions: number; open: number } | null>(null);
	let countsSeq = 0;

	let mine = $derived(merchants.filter((m) => m.kind === kind));
	let options = $derived<SelectOption<string>[]>(mine.map((m) => ({ value: String(m.id), label: m.name })));
	let stats = $derived(result ? importStats(result.data) : []);

	/** Counts come from the review endpoint (it knows the open orders); the merchant list only has the suggestions. */
	async function loadCounts(id: string) {
		const mine = ++countsSeq;
		if (!id) {
			openCounts = null;
			return;
		}
		try {
			const r = await getMerchantReview(Number(id));
			if (mine === countsSeq) openCounts = { suggestions: r.suggestions_count, open: r.open_orders_count };
		} catch {
			if (mine === countsSeq) openCounts = null; // the card is optional
		}
	}
	$effect(() => {
		void loadCounts(merchantId);
	});

	const reloadMerchants = () => listMerchants().then((m) => (merchants = m));

	listMerchants()
		.then((m) => {
			merchants = m;
			merchantId = mine[0] ? String(mine[0].id) : '';
		})
		.catch((e) => (error = e.message))
		.finally(() => (loaded = true));

	async function upload(files: FileList | File[]) {
		const file = files[0];
		if (!file) return;
		busy = true;
		result = null;
		error = '';
		try {
			if (!merchantId) {
				// First upload: the merchant account is created on the way
				const created = await createMerchant({ kind });
				merchants = [...merchants, created];
				merchantId = String(created.id);
			}
			result = { name: file.name, data: await importMerchantOrders(Number(merchantId), file) };
			reloadMerchants();
			loadCounts(merchantId);
		} catch (e) {
			error = `${file.name}: ${(e as Error).message}`;
		} finally {
			busy = false;
			if (input) input.value = '';
		}
	}
</script>

<section class="merchant">
	<h2 class="section first">{t(`${kind}.title`)}</h2>
	<p class="muted small hint">{t(`${kind}.intro`)}</p>

	<div class="card help">
		<strong>{t(`${kind}.stepsTitle`)}</strong>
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
		<div class="error"><CircleAlert size={18} /> <span class="break-anywhere">{error}</span></div>
	{/if}

	{#if loaded}
		{#if mine.length > 1}
			<div class="target">
				<span class="muted">{t('merchantImport.merchant')}</span>
				<Select {options} bind:value={merchantId} label={t('merchantImport.merchant')} />
			</div>
		{/if}

		<label
			class="drop"
			class:dragging
			class:busy
			ondragover={(e) => {
				e.preventDefault();
				dragging = true;
			}}
			ondragleave={() => (dragging = false)}
			ondrop={(e) => {
				e.preventDefault();
				dragging = false;
				if (e.dataTransfer?.files) upload(e.dataTransfer.files);
			}}
		>
			<span class="icon"><Upload size={22} /></span>
			<strong>{busy ? t('merchantImport.importing') : t(`${kind}.drop`)}</strong>
			<span class="muted">{t('import.orClick')}</span>
			<input
				bind:this={input}
				type="file"
				accept=".zip,.csv,application/zip,text/csv"
				onchange={(e) => e.currentTarget.files && upload(e.currentTarget.files)}
				disabled={busy}
			/>
		</label>
	{/if}

	{#if result}
		<div class="card result">
			<span class="ok-icon"><Check size={18} /></span>
			<div class="info">
				<strong class="file"><MiddleTruncate text={result.name} /></strong>
				<div class="stats">
					{#each stats as s (s.key)}
						<span><b>{s.count}</b> {t(`${kind}.stat.${s.key}`, { count: s.count })}</span>
					{/each}
				</div>
			</div>
			<a class="go" href="/transactions">{t('merchantImport.toTransactions')} →</a>
		</div>
	{/if}

	{#if openCounts && (openCounts.suggestions > 0 || openCounts.open > 0)}
		<div class="card review-card">
			<span class="ok-icon warn-icon"><ListChecks size={18} /></span>
			<div class="info">
				<strong>{t('review.cardTitle')}</strong>
				<div class="stats">
					{#if openCounts.suggestions}
						<span>{t('review.summary.suggestions', { count: openCounts.suggestions })}</span>
					{/if}
					{#if openCounts.open}
						<span>{t('review.summary.open', { count: openCounts.open })}</span>
					{/if}
				</div>
			</div>
			<a class="primary-link" href={`/import/review/${merchantId}`}>{t('review.cardAction')} →</a>
		</div>
	{/if}
</section>

<style>
	.merchant {
		min-width: 0;
	}
	.section.first {
		margin: 0 0 0.25rem;
	}
	.hint {
		margin: 0 0 0.85rem;
	}
	.help {
		margin-bottom: 1rem;
	}
	.help ol {
		margin: 0.5rem 0 0.75rem;
		padding-left: 1.2rem;
		display: grid;
		gap: 0.25rem;
		font-size: 0.9rem;
		color: var(--muted);
	}
	.ext {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		font-size: 0.9rem;
		font-weight: 600;
	}
	.target {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem 0.75rem;
		margin-bottom: 0.85rem;
		font-size: 0.9rem;
	}
	.target :global(.select-trigger) {
		min-width: min(16rem, 100%);
	}
	.drop {
		position: relative;
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 0.4rem;
		padding: 1.75rem 1rem;
		border: 2px dashed var(--border);
		border-radius: var(--radius);
		background: var(--surface);
		color: var(--text);
		font-size: 1rem;
		text-align: center;
		cursor: pointer;
		transition:
			border-color 0.15s,
			background 0.15s;
	}
	.drop:hover,
	.drop.dragging {
		border-color: var(--accent);
		background: color-mix(in srgb, var(--accent-soft) 50%, var(--surface));
	}
	.drop.busy {
		opacity: 0.7;
	}
	.drop input {
		position: absolute;
		inset: 0;
		opacity: 0;
		cursor: pointer;
	}
	.icon {
		display: grid;
		place-items: center;
		width: 2.9rem;
		height: 2.9rem;
		border-radius: 16px;
		background: var(--gradient);
		color: #fff;
		margin-bottom: 0.2rem;
		box-shadow: 0 8px 20px rgb(16 185 129 / 0.3);
	}
	.result {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem 1rem;
		margin-top: 1rem;
	}
	.result .info {
		flex: 1 1 14rem;
		min-width: 0;
	}
	.file {
		display: block;
	}
	.go {
		flex: none;
		white-space: nowrap;
		margin-left: auto;
	}
	.ok-icon {
		display: grid;
		place-items: center;
		width: 2.4rem;
		height: 2.4rem;
		border-radius: 999px;
		background: var(--accent-soft);
		color: var(--accent-strong);
		flex: none;
	}
	.review-card {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem 1rem;
	}
	.review-card .info {
		flex: 1 1 14rem;
		min-width: 0;
	}
	.warn-icon {
		background: var(--warn-soft);
		color: var(--warn);
	}
	.primary-link {
		flex: none;
		padding: 0.5rem 1.1rem;
		border-radius: 999px;
		background: var(--gradient);
		color: #fff;
		font-weight: 600;
		font-size: 0.9rem;
		text-decoration: none;
		white-space: nowrap;
		margin-left: auto;
	}
	.stats {
		display: flex;
		flex-wrap: wrap;
		gap: 0.4rem 1.2rem;
		font-size: 0.87rem;
		color: var(--muted);
		margin-top: 0.2rem;
	}
	.stats b {
		color: var(--text);
	}
</style>
