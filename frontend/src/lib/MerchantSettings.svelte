<script lang="ts">
	import { createMerchant, deleteMerchant, listMerchants, updateMerchant } from './api';
	import { dateTime, day } from './format';
	import type { MerchantAccount, MerchantKind } from './types';
	import { DEFAULT_PATTERNS } from './merchants';
	import { t } from './i18n/index.svelte';
	import ShoppingBag from '@lucide/svelte/icons/shopping-bag';
	import Wallet from '@lucide/svelte/icons/wallet';
	import Plus from '@lucide/svelte/icons/plus';
	import Pencil from '@lucide/svelte/icons/pencil';
	import Check from '@lucide/svelte/icons/check';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';

	/** Household settings for merchant accounts (Amazon, PayPal): list, add, edit, delete. */
	const KINDS: MerchantKind[] = ['amazon', 'paypal'];
	/** Without own heading and icon: the page header above already names the topic */
	let { bare = false }: { bare?: boolean } = $props();

	let accounts = $state<MerchantAccount[]>([]);
	let loaded = $state(false);
	let error = $state('');
	let notice = $state('');
	let busy = $state(false);
	let draft = $state<{ id: number; name: string; match_pattern: string } | null>(null);
	let confirmId = $state<number | null>(null);

	const load = () =>
		listMerchants()
			.then((a) => (accounts = a))
			.catch((e) => (error = e.message))
			.finally(() => (loaded = true));
	load();

	async function run(fn: () => Promise<unknown>, message = '') {
		busy = true;
		try {
			await fn();
			error = '';
			notice = message;
		} catch (e) {
			error = (e as Error).message;
			notice = '';
		} finally {
			busy = false;
		}
	}

	const add = (kind: MerchantKind) =>
		run(async () => {
			const created = await createMerchant({ kind });
			accounts = [...accounts, created];
			draft = null;
		});

	const save = () =>
		run(async () => {
			if (!draft) return;
			const updated = await updateMerchant(draft.id, { name: draft.name.trim(), match_pattern: draft.match_pattern.trim() });
			accounts = accounts.map((a) => (a.id === updated.id ? updated : a));
			draft = null;
		}, t('merchants.saved'));

	const remove = (a: MerchantAccount) =>
		run(async () => {
			await deleteMerchant(a.id);
			accounts = accounts.filter((x) => x.id !== a.id);
			confirmId = null;
			draft = null;
		});

	function edit(a: MerchantAccount) {
		confirmId = null;
		draft = draft?.id === a.id ? null : { id: a.id, name: a.name, match_pattern: a.match_pattern };
	}

	const period = (a: MerchantAccount) =>
		a.first_order_date && a.last_order_date
			? t('merchants.stats.period', { from: day(a.first_order_date), to: day(a.last_order_date) })
			: '';
</script>

<section class="card">
	{#if !bare}
		<div class="title">
			<span class="ic"><ShoppingBag size={18} /></span>
			<div>
				<h2>{t('merchants.title')}</h2>
				<p class="muted small">{t('merchants.intro')}</p>
			</div>
		</div>
	{:else}
		<p class="muted small intro">{t('merchants.intro')}</p>
	{/if}

	{#if error}<div class="error">{error}</div>{/if}

	{#if loaded}
		{#if accounts.length}
			<ul class="list">
				{#each accounts as a (a.id)}
					<li>
						<div class="row-head">
							<div class="who">
								<strong class="name">
									{#if a.kind === 'paypal'}<Wallet size={15} />{:else}<ShoppingBag size={15} />{/if}
									<span class="truncate" title={a.name}>{a.name}</span>
								</strong>
								<span class="stats muted small">
									<span>{t('merchants.stats.orders', { count: a.orders_count })}</span>
									<span>{t('merchants.stats.linked', { count: a.linked_count })}</span>
									{#if a.suggested_count > 0}<span class="sug">{t('merchants.stats.suggested', { count: a.suggested_count })}</span>{/if}
								</span>
								<span class="stats muted small">
									{#if period(a)}<span>{period(a)}</span>{/if}
									<span>
										{a.last_import_at
											? t('merchants.stats.lastImport', { when: dateTime(a.last_import_at) })
											: t('merchants.stats.neverImported')}
									</span>
								</span>
							</div>
							<button
								type="button"
								class="ghost small edit"
								aria-label={t('merchants.edit') + ': ' + a.name}
								aria-expanded={draft?.id === a.id}
								onclick={() => edit(a)}
							>
								<Pencil size={16} />
							</button>
						</div>

						{#if draft && draft.id === a.id}
							<div class="editor">
								<label>
									{t('merchants.nameLabel')}
									<input bind:value={draft.name} maxlength="100" />
								</label>
								<details class="adv">
									<summary><ChevronRight size={14} /> {t('merchants.advanced')}</summary>
									<label>
										{t('merchants.patternLabel')}
										<input bind:value={draft.match_pattern} maxlength="255" spellcheck="false" autocomplete="off" class="mono" />
									</label>
									<p class="muted small">{t('merchants.patternHint', { pattern: DEFAULT_PATTERNS[a.kind] })}</p>
								</details>
								{#if confirmId === a.id}
									<div class="confirm" role="alertdialog" aria-label={t('merchants.deleteYes')}>
										<p class="small break-anywhere">{t('merchants.deleteConfirm', { name: a.name })}</p>
										<div class="actions">
											<button type="button" class="danger" disabled={busy} onclick={() => remove(a)}>{t('merchants.deleteYes')}</button>
											<button type="button" class="secondary" onclick={() => (confirmId = null)}>{t('common.cancel')}</button>
										</div>
									</div>
								{:else}
									<div class="actions">
										<button type="button" disabled={busy || !draft.name.trim()} onclick={save}>{t('merchants.save')}</button>
										<button type="button" class="secondary" onclick={() => (draft = null)}>{t('common.cancel')}</button>
										<button type="button" class="danger del" onclick={() => (confirmId = a.id)}>{t('common.delete')}</button>
									</div>
								{/if}
							</div>
						{/if}
					</li>
				{/each}
			</ul>
		{:else}
			<p class="muted small empty">{t('merchants.empty')}</p>
		{/if}

		<div class="foot">
			{#each KINDS as kind (kind)}
				<button type="button" class="secondary add" disabled={busy} onclick={() => add(kind)}>
					<Plus size={15} />
					{t(`merchants.add.${kind}`)}
				</button>
			{/each}
			{#if notice}<span class="saved small"><Check size={15} /> {notice}</span>{/if}
		</div>
	{/if}
</section>

<style>
	.intro {
		margin: 0 0 0.75rem;
		max-width: 46rem;
	}
	.title {
		display: flex;
		gap: 0.85rem;
		align-items: flex-start;
		margin-bottom: 0.5rem;
	}
	.title h2 {
		margin: 0 0 0.2rem;
	}
	.title p {
		margin: 0;
		max-width: 46rem;
	}
	.ic {
		display: grid;
		place-items: center;
		width: 2.4rem;
		height: 2.4rem;
		flex: none;
		border-radius: 12px;
		background: var(--accent-soft);
		color: var(--accent-strong);
	}
	.list {
		list-style: none;
		margin: 0;
		padding: 0;
	}
	.list li {
		padding: 0.85rem 0;
		border-top: 1px solid var(--border);
	}
	.row-head {
		display: flex;
		align-items: flex-start;
		gap: 0.75rem;
	}
	.name {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		min-width: 0;
		color: var(--text);
	}
	.name > :global(svg) {
		flex: none;
		color: var(--accent-strong);
	}
	.who {
		flex: 1;
		min-width: 0;
		display: grid;
		gap: 0.15rem;
	}
	.stats {
		display: flex;
		flex-wrap: wrap;
		gap: 0 0.9rem;
	}
	.sug {
		color: var(--warn);
		font-weight: 600;
	}
	.edit {
		flex: none;
	}
	.editor {
		display: grid;
		gap: 0.85rem;
		margin-top: 0.85rem;
		padding: 0.9rem;
		border-radius: var(--radius-sm);
		background: var(--surface);
		border: 1px solid var(--border);
	}
	.editor label {
		display: grid;
		gap: 0.3rem;
		min-width: 0;
	}
	.editor input {
		width: 100%;
		min-width: 0;
	}
	.mono {
		font-family: ui-monospace, 'SF Mono', 'Cascadia Mono', Menlo, Consolas, monospace;
		font-size: 0.85rem;
	}
	.adv summary {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		cursor: pointer;
		font-size: 0.85rem;
		font-weight: 600;
		color: var(--muted);
		list-style: none;
		margin-bottom: 0.6rem;
	}
	.adv summary::-webkit-details-marker {
		display: none;
	}
	.adv[open] summary :global(svg) {
		transform: rotate(90deg);
	}
	.adv p {
		margin: 0.4rem 0 0;
	}
	.actions {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem;
	}
	.del {
		margin-left: auto;
	}
	.confirm p {
		margin: 0 0 0.6rem;
	}
	.empty {
		border-top: 1px solid var(--border);
		padding-top: 0.85rem;
		margin: 0;
	}
	.foot {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.75rem;
		padding-top: 0.85rem;
		border-top: 1px solid var(--border);
	}
	.add {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		border-radius: 999px;
		padding: 0.45rem 0.9rem;
	}
	.saved {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		color: var(--accent-strong);
	}
</style>
