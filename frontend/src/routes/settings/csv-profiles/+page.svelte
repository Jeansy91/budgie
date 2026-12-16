<script lang="ts">
	import { api } from '#lib/api.ts';
	import { PageHeader } from '#lib/ui/index.ts';
	import { day } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import type { CsvProfile } from '#lib/types.ts';
	import FileSpreadsheet from '@lucide/svelte/icons/file-spreadsheet';

	let profiles = $state<CsvProfile[]>([]);
	let loaded = $state(false);
	let error = $state('');

	const load = () =>
		api<CsvProfile[]>('/imports/csv/profiles')
			.then((p) => (profiles = p))
			.catch((e) => (error = e.message))
			.finally(() => (loaded = true));
	load();

	async function remove(p: CsvProfile) {
		if (!confirm(t('settings.csv.confirmDelete', { name: p.name }))) return;
		try {
			await api(`/imports/csv/profiles/${p.id}`, { method: 'DELETE' });
			error = '';
		} catch (e) {
			error = (e as Error).message;
		}
		await load();
	}
</script>

<svelte:head><title>{t('settings.sections.csvProfiles')} · Budgie</title></svelte:head>

<PageHeader
	title={t('settings.sections.csvProfiles')}
	backHref="/settings"
	backLabel={t('nav.settings')}
	subtitle={t('settings.csv.intro')}
/>
{#if error}<div class="error">{error}</div>{/if}

{#if loaded}
	<section class="card narrow">
		{#if profiles.length}
			<ul class="list">
				{#each profiles as p (p.id)}
					<li>
						<span class="ic"><FileSpreadsheet size={18} /></span>
						<span class="who">
							<strong class="break-anywhere">{p.name}</strong>
							<span class="muted small">{t('settings.csv.created', { when: day(p.created_at.slice(0, 10)) })}</span>
						</span>
						<button class="ghost small" onclick={() => remove(p)} aria-label={t('settings.csv.delete', { name: p.name })}>
							{t('common.delete')}
						</button>
					</li>
				{/each}
			</ul>
		{:else}
			<p class="muted empty">{t('settings.csv.empty')} <a href="/import">{t('settings.csv.toImport')}</a></p>
		{/if}
	</section>
{/if}

<style>
	.narrow {
		max-width: 56rem;
	}
	.list {
		list-style: none;
		margin: 0;
		padding: 0;
	}
	li {
		display: flex;
		align-items: center;
		gap: 0.8rem;
		padding: 0.7rem 0;
	}
	li + li {
		border-top: 1px solid var(--border);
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
	.empty {
		margin: 0;
	}
</style>
