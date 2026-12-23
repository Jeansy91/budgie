<!--
	Saved column assignments for CSV files: list and delete.
-->
<script lang="ts">
	import { api } from '#lib/api.ts';
	import { Modal } from '#lib/ui/index.ts';
	import { day } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import type { CsvProfile } from '#lib/types.ts';
	import FileSpreadsheet from '@lucide/svelte/icons/file-spreadsheet';

	let { onclose }: { onclose: () => void } = $props();

	let profiles = $state<CsvProfile[]>([]);
	let loaded = $state(false);
	let error = $state('');
	let confirmId = $state<number | null>(null);
	let busy = $state(false);

	const load = () =>
		api<CsvProfile[]>('/imports/csv/profiles')
			.then((p) => (profiles = p))
			.catch((e) => (error = e.message))
			.finally(() => (loaded = true));
	load();

	async function remove(p: CsvProfile) {
		busy = true;
		try {
			await api(`/imports/csv/profiles/${p.id}`, { method: 'DELETE' });
			error = '';
		} catch (e) {
			error = (e as Error).message;
		}
		confirmId = null;
		await load();
		busy = false;
	}
</script>

<Modal open title={t('accountsPage.templates.title')} subtitle={t('accountsPage.templates.intro')} {onclose}>
	{#if error}<div class="error">{error}</div>{/if}
	{#if profiles.length}
		<ul>
			{#each profiles as p (p.id)}
				<li>
					<span class="ic"><FileSpreadsheet size={18} /></span>
					<span class="who">
						<strong class="break-anywhere">{p.name}</strong>
						<span class="muted small">{t('accountsPage.templates.created', { when: day(p.created_at.slice(0, 10)) })}</span>
					</span>
					{#if confirmId === p.id}
						<div class="confirm" role="group" aria-label={t('accountsPage.templates.confirmDelete', { name: p.name })}>
							<span class="small break-anywhere">{t('accountsPage.templates.confirmDelete', { name: p.name })}</span>
							<button type="button" class="danger" disabled={busy} onclick={() => remove(p)}>{t('common.delete')}</button>
							<button type="button" class="ghost" onclick={() => (confirmId = null)}>{t('common.cancel')}</button>
						</div>
					{:else}
						<button
							type="button"
							class="ghost"
							onclick={() => (confirmId = p.id)}
							aria-label={t('accountsPage.templates.delete', { name: p.name })}
						>
							{t('common.delete')}
						</button>
					{/if}
				</li>
			{/each}
		</ul>
	{:else if loaded && !error}
		<p class="muted">{t('accountsPage.templates.empty')}</p>
	{/if}
	{#snippet footer()}
		<button type="button" class="secondary" onclick={onclose}>{t('common.close')}</button>
	{/snippet}
</Modal>

<style>
	ul {
		list-style: none;
		margin: 0;
		padding: 0;
	}
	li {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem 0.75rem;
		padding: 0.7rem 0;
	}
	li + li {
		border-top: 1px solid var(--border);
	}
	li button {
		min-height: 2.75rem;
	}
	.ic {
		display: grid;
		place-items: center;
		width: 2.2rem;
		height: 2.2rem;
		flex: none;
		border-radius: 12px;
		background: var(--accent-soft);
		color: var(--accent-strong);
	}
	.who {
		display: flex;
		flex-direction: column;
		flex: 1;
		min-width: 0;
	}
	.confirm {
		display: flex;
		flex-wrap: wrap;
		justify-content: flex-end;
		align-items: center;
		gap: 0.25rem 0.5rem;
		width: 100%;
	}
	p {
		margin: 0;
	}
</style>
