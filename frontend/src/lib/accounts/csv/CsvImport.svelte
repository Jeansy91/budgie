<!--
	CSV upload in a dialog. A file in an unknown layout swaps the dialog for the column assignment
	(never two dialogs on top of each other) and comes back with the results.
	Mounted while open: state starts fresh every time.
-->
<script lang="ts">
	import { untrack } from 'svelte';
	import { api, ApiError } from '#lib/api.ts';
	import CsvMapping from '#lib/accounts/csv/CsvMapping.svelte';
	import DropZone from '#lib/DropZone.svelte';
	import { MiddleTruncate, Modal, Select, type SelectOption } from '#lib/ui/index.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import type { Account, CsvFormat, CsvPreview, ImportResult } from '#lib/types.ts';
	import CircleAlert from '@lucide/svelte/icons/circle-alert';
	import Check from '@lucide/svelte/icons/check';

	let {
		accounts,
		preselect,
		onimported,
		ontemplates,
		onclose
	}: {
		accounts: Account[];
		/** Account to import into; without it the file's IBAN decides */
		preselect?: number;
		onimported: () => void;
		ontemplates: () => void;
		onclose: () => void;
	} = $props();

	const accountOptions = $derived<SelectOption<string>[]>([
		{ value: '', label: t('import.autoAccount') },
		// Cash accounts are filled by hand only
		...accounts
			.filter((a) => !a.is_cash)
			.map((a) => ({ value: String(a.id), label: a.name, hint: a.iban ? '…' + a.iban.slice(-4) : undefined }))
	]);
	let accountId = $state(untrack(() => (preselect ? String(preselect) : '')));
	let results = $state<{ name: string; result?: ImportResult; error?: string }[]>([]);
	let busy = $state(false);
	let formats = $state<CsvFormat[]>([]);
	// Files in an unknown layout, waiting for a column assignment
	let pending = $state<{ file: File; preview: CsvPreview }[]>([]);

	// Only feeds the hint: without it the dialog works the same
	api<CsvFormat[]>('/imports/csv/formats')
		.then((f) => (formats = f))
		.catch(() => {});
	const bankNames = $derived(formats.map((f) => f.name.replace(/ \(.*\)$/, '')).filter((n, i, a) => a.indexOf(n) === i));

	async function send(file: File, mapping?: object, saveAs?: string) {
		const form = new FormData();
		form.append('file', file);
		if (accountId) form.append('account_id', accountId);
		if (mapping) form.append('mapping', JSON.stringify(mapping));
		if (saveAs) form.append('save_as', saveAs);
		return api<ImportResult>('/imports/csv', { method: 'POST', form });
	}

	async function importFile(file: File, mapping?: object, saveAs?: string) {
		try {
			results.push({ name: file.name, result: await send(file, mapping, saveAs) });
		} catch (err) {
			if (err instanceof ApiError && err.code === 'unknown_format') {
				const form = new FormData();
				form.append('file', file);
				try {
					pending.push({ file, preview: await api<CsvPreview>('/imports/csv/preview', { method: 'POST', form }) });
				} catch (e) {
					results.push({ name: file.name, error: (e as Error).message });
				}
			} else {
				results.push({ name: file.name, error: (err as Error).message });
			}
		}
	}

	async function upload(files: File[]) {
		busy = true;
		results = [];
		pending = [];
		for (const file of files) await importFile(file);
		busy = false;
		onimported();
	}

	async function importMapped(mapping: object, saveAs: string) {
		const [first, ...rest] = pending;
		busy = true;
		pending = [];
		await importFile(first.file, mapping, saveAs);
		// A saved template may already recognize the remaining files
		for (const p of rest) await importFile(p.file);
		busy = false;
		onimported();
	}
</script>

{#if pending.length}
	{#key pending[0].file}
		<CsvMapping
			filename={pending[0].file.name}
			preview={pending[0].preview}
			{busy}
			onsubmit={importMapped}
			oncancel={() => (pending = pending.slice(1))}
		/>
	{/key}
{:else}
	<Modal open title={t('accountsPage.addCsv')} width="36rem" closable={!busy} {onclose}>
		<div class="csv">
			<p class="muted small">{t('import.csvHint', { banks: bankNames.join(', ') })}</p>

			<DropZone
				title={busy ? t('import.importing') : t('import.drop')}
				hint={t('import.orClick')}
				accept=".csv,text/csv"
				multiple
				{busy}
				onfiles={upload}
			/>

			<div class="field">
				<span>{t('import.into')}</span>
				<Select options={accountOptions} bind:value={accountId} label={t('common.account')} />
			</div>

			{#if results.length}
				<ul class="results" aria-live="polite">
					{#each results as r, i (i)}
						<li class:failed={r.error}>
							{#if r.error}
								<CircleAlert size={18} />
								<span class="info"><strong>{r.name}:</strong> {r.error}</span>
							{:else if r.result}
								<span class="ok-icon"><Check size={18} /></span>
								<div class="info">
									<strong class="file"><MiddleTruncate text={r.name} /></strong>
									{#if r.result.format_name}<span class="badge">{r.result.format_name}</span>{/if}
									{#if r.result.account_created}<span class="badge accent">{t('import.newAccount')}</span>{/if}
									<div class="stats">
										<span><b>{r.result.rows_imported}</b> {t('import.new')}</span>
										<span><b>{r.result.rows_duplicate}</b> {t('import.duplicate')}</span>
										<span><b>{r.result.rows_categorized}</b> {t('import.byRule')}</span>
									</div>
								</div>
								<a class="go" href="/transactions/review">{t('import.categorize')} →</a>
							{/if}
						</li>
					{/each}
				</ul>
			{/if}
		</div>
		{#snippet footer()}
			<button type="button" class="link small templates" onclick={ontemplates} disabled={busy}>{t('accountsPage.templates.title')}</button>
			<button type="button" class="secondary" onclick={onclose} disabled={busy}>{t('common.close')}</button>
		{/snippet}
	</Modal>
{/if}

<style>
	.csv {
		display: flex;
		flex-direction: column;
		gap: 0.85rem;
	}
	.csv p {
		margin: 0;
	}
	.csv :global(.select-trigger) {
		width: 100%;
	}
	.results {
		list-style: none;
		margin: 0;
		padding: 0;
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: 0.5rem;
	}
	.results li {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem 0.75rem;
		padding: 0.65rem 0.75rem;
		border-radius: var(--radius-sm);
		background: var(--surface-2);
	}
	.results li.failed {
		flex-wrap: nowrap;
		background: var(--expense-soft);
		color: var(--expense);
		overflow-wrap: anywhere;
	}
	.results li.failed :global(svg) {
		flex: none;
	}
	.info {
		flex: 1 1 12rem;
		min-width: 0;
	}
	.file {
		display: block;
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
	.go {
		flex: none;
		margin-left: auto;
		white-space: nowrap;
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
	.templates {
		margin-right: auto;
		min-height: 2.75rem;
	}
</style>
