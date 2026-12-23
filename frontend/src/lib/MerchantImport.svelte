<script lang="ts">
	import { AMAZON_EXPORT_URL, PAYPAL_ACTIVITY_URL, createMerchant, getMerchantReview, importMerchantOrders, listMerchants } from './api';
	import { importStats } from './merchants';
	import { day } from './format';
	import { MiddleTruncate, Select, type SelectOption } from './ui';
	import { t } from './i18n/index.svelte';
	import type { MerchantAccount, MerchantImportResult, MerchantKind } from './types';
	import Upload from '@lucide/svelte/icons/upload';
	import Check from '@lucide/svelte/icons/check';
	import CircleAlert from '@lucide/svelte/icons/circle-alert';
	import ChevronDown from '@lucide/svelte/icons/chevron-down';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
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
	let current = $derived(mine.find((m) => String(m.id) === merchantId));
	// Items waiting for the review page
	let pending = $derived(openCounts ? openCounts.suggestions + openCounts.open : 0);
	let showHelp = $state(false);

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

<!-- Drag and drop is a shortcut; the file input in the card is the accessible control -->
<!-- svelte-ignore a11y_no_static_element_interactions -->
<section
	class="card merchant"
	class:dragging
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
	<div class="top">
		<div class="titles">
			<h2>{t(`${kind}.title`)}</h2>
			<p class="muted small meta">
				{#if loaded}
					{current?.last_import_at
						? t('merchantImport.lastImport', { when: day(current.last_import_at.slice(0, 10)) })
						: t('merchantImport.empty')}
				{/if}
			</p>
			{#if pending > 0 && openCounts}
				<p class="muted small meta">
					{[
						openCounts.suggestions ? t('review.summary.suggestions', { count: openCounts.suggestions }) : '',
						openCounts.open ? t('review.summary.open', { count: openCounts.open }) : ''
					]
						.filter(Boolean)
						.join(' · ')}
				</p>
			{/if}
		</div>
		{#if pending > 0}
			<a class="pill" href={`/import/review/${merchantId}`}>{t('merchantImport.toReview', { count: pending })} →</a>
		{/if}
	</div>

	<p class="muted small intro">{t(`${kind}.intro`)}</p>

	<button type="button" class="link small toggle" onclick={() => (showHelp = !showHelp)} aria-expanded={showHelp}>
		{t(`${kind}.stepsTitle`)}
		{#if showHelp}<ChevronDown size={16} />{:else}<ChevronRight size={16} />{/if}
	</button>
	{#if showHelp}
		<div class="help">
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
	{/if}

	{#if error}
		<div class="error"><CircleAlert size={18} /> <span class="break-anywhere">{error}</span></div>
	{/if}

	{#if loaded}
		<div class="bottom">
			{#if mine.length > 1}
				<div class="target">
					<span class="muted">{t('merchantImport.merchant')}</span>
					<Select {options} bind:value={merchantId} label={t('merchantImport.merchant')} />
				</div>
			{/if}
			<label class="upload" class:busy title={t(`${kind}.drop`)}>
				<Upload size={16} />
				<span>{busy ? t('merchantImport.importing') : t('merchantImport.upload')}</span>
				<input
					bind:this={input}
					type="file"
					accept=".zip,.csv,application/zip,text/csv"
					onchange={(e) => e.currentTarget.files && upload(e.currentTarget.files)}
					disabled={busy}
				/>
			</label>
		</div>
	{/if}

	{#if result}
		<div class="result">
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
</section>

<style>
	.merchant {
		min-width: 0;
		margin: 0;
		display: flex;
		flex-direction: column;
		gap: 0.6rem;
		transition:
			border-color 0.15s,
			background 0.15s;
	}
	.merchant.dragging {
		border-color: var(--accent);
		background: color-mix(in srgb, var(--accent-soft) 50%, var(--surface));
	}
	.top {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		flex-wrap: wrap;
		gap: 0.5rem 0.75rem;
	}
	.titles {
		flex: 1 1 10rem;
		min-width: 0;
	}
	h2 {
		margin: 0;
		font-size: 1.05rem;
	}
	.meta,
	.intro {
		margin: 0.1rem 0 0;
	}
	.intro {
		margin: 0;
	}
	/* Amber pill: there is something to review */
	.pill {
		flex: none;
		padding: 0.25rem 0.75rem;
		border-radius: 999px;
		background: var(--warn-soft);
		color: var(--warn);
		font-weight: 650;
		font-size: 0.82rem;
		text-decoration: none;
		white-space: nowrap;
	}
	.pill:hover {
		filter: brightness(0.96);
	}
	.toggle {
		align-self: flex-start;
		display: inline-flex;
		align-items: center;
		gap: 0.25rem;
	}
	.help {
		padding: 0.75rem 1rem;
		border-radius: var(--radius-sm);
		background: var(--surface-2);
	}
	.help ol {
		margin: 0 0 0.6rem;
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
	.error {
		margin: 0;
	}
	.bottom {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem 0.75rem;
		margin-top: auto;
		padding-top: 0.25rem;
	}
	.target {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem 0.75rem;
		font-size: 0.9rem;
	}
	.target :global(.select-trigger) {
		min-width: min(12rem, 100%);
	}
	/* File input styled as a button; the real input stays focusable */
	.upload {
		position: relative;
		display: inline-flex;
		flex-direction: row;
		align-items: center;
		gap: 0.45rem;
		padding: 0.55rem 1.1rem;
		border-radius: 999px;
		background: var(--surface-2);
		color: var(--text);
		font-size: 0.9rem;
		font-weight: 600;
		cursor: pointer;
	}
	.upload:hover {
		background: var(--surface-3);
	}
	.upload:focus-within {
		box-shadow: var(--ring);
	}
	.upload.busy {
		opacity: 0.7;
	}
	.upload input {
		position: absolute;
		inset: 0;
		opacity: 0;
		cursor: pointer;
		width: 100%;
	}
	.result {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem 0.75rem;
		padding: 0.6rem 0.75rem;
		border-radius: var(--radius-sm);
		background: var(--surface-2);
	}
	.result .info {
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
		border-radius: 999px;
		background: var(--accent-soft);
		color: var(--accent-strong);
		flex: none;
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
