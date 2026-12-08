<script lang="ts">
	import { AMAZON_EXPORT_URL, createMerchant, importMerchantOrders, listMerchants } from './api';
	import { importStats } from './merchants';
	import { MiddleTruncate, Select, type SelectOption } from './ui';
	import { t } from './i18n/index.svelte';
	import type { MerchantAccount, MerchantImportResult } from './types';
	import Upload from '@lucide/svelte/icons/upload';
	import Check from '@lucide/svelte/icons/check';
	import CircleAlert from '@lucide/svelte/icons/circle-alert';
	import ExternalLink from '@lucide/svelte/icons/external-link';
	import Plus from '@lucide/svelte/icons/plus';

	/** Upload of an Amazon order export (ZIP as downloaded, or the order-history CSV). */
	let merchants = $state<MerchantAccount[]>([]);
	let loaded = $state(false);
	let merchantId = $state('');
	let busy = $state(false);
	let dragging = $state(false);
	let error = $state('');
	let result = $state<{ name: string; data: MerchantImportResult } | null>(null);
	let input = $state<HTMLInputElement>();

	let options = $derived<SelectOption<string>[]>(merchants.map((m) => ({ value: String(m.id), label: m.name })));
	let stats = $derived(result ? importStats(result.data) : []);

	listMerchants()
		.then((m) => {
			merchants = m;
			merchantId = m[0] ? String(m[0].id) : '';
		})
		.catch((e) => (error = e.message))
		.finally(() => (loaded = true));

	async function create() {
		busy = true;
		try {
			const m = await createMerchant({ kind: 'amazon', name: 'Amazon' });
			merchants = [...merchants, m];
			merchantId = String(m.id);
			error = '';
		} catch (e) {
			error = (e as Error).message;
		} finally {
			busy = false;
		}
	}

	async function upload(files: FileList | File[]) {
		const file = files[0];
		if (!file || !merchantId) return;
		busy = true;
		result = null;
		error = '';
		try {
			result = { name: file.name, data: await importMerchantOrders(Number(merchantId), file) };
			listMerchants().then((m) => (merchants = m));
		} catch (e) {
			error = `${file.name}: ${(e as Error).message}`;
		} finally {
			busy = false;
			if (input) input.value = '';
		}
	}
</script>

<section class="amazon">
	<h2 class="section first">{t('amazon.title')}</h2>
	<p class="muted small hint">{t('amazon.intro')}</p>

	<div class="card help">
		<strong>{t('amazon.stepsTitle')}</strong>
		<ol>
			<li>{t('amazon.step1')}</li>
			<li>{t('amazon.step2')}</li>
			<li>{t('amazon.step3')}</li>
		</ol>
		<a class="ext" href={AMAZON_EXPORT_URL} target="_blank" rel="noopener noreferrer">
			{t('amazon.openLink')}
			<ExternalLink size={14} />
		</a>
	</div>

	{#if error}
		<div class="error"><CircleAlert size={18} /> <span class="break-anywhere">{error}</span></div>
	{/if}

	{#if loaded}
		{#if !merchants.length}
			<div class="create">
				<span class="muted small">{t('amazon.createHint')}</span>
				<button type="button" class="secondary" disabled={busy} onclick={create}>
					<Plus size={15} />
					{t('amazon.create')}
				</button>
			</div>
		{:else}
			{#if merchants.length > 1}
				<div class="target">
					<span class="muted">{t('amazon.merchant')}</span>
					<Select {options} bind:value={merchantId} label={t('amazon.merchant')} />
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
				<strong>{busy ? t('amazon.importing') : t('amazon.drop')}</strong>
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
	{/if}

	{#if result}
		<div class="card result">
			<span class="ok-icon"><Check size={18} /></span>
			<div class="info">
				<strong class="file"><MiddleTruncate text={result.name} /></strong>
				<div class="stats">
					{#each stats as s (s.key)}
						<span><b>{s.count}</b> {t(`amazon.stat.${s.key}`, { count: s.count })}</span>
					{/each}
				</div>
			</div>
			<a class="go" href="/transactions">{t('amazon.toTransactions')} →</a>
		</div>
	{/if}
</section>

<style>
	.amazon {
		margin-top: 2rem;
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
	.create {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.6rem 1rem;
		margin-bottom: 1rem;
	}
	.create button {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		border-radius: 999px;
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
