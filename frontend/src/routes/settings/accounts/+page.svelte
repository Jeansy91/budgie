<script lang="ts">
	import { api } from '#lib/api.ts';
	import { Checkbox, PageHeader, Switch } from '#lib/ui/index.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import type { Account, User } from '#lib/types.ts';
	import { iban, money } from '#lib/format.ts';
	import { groupAccountsByBank } from '#lib/accounts.ts';
	import Landmark from '@lucide/svelte/icons/landmark';
	import Pencil from '@lucide/svelte/icons/pencil';

	let { data } = $props();
	let users = $state<User[]>([]);
	let accounts = $state<Account[]>([]);
	let error = $state('');
	let notice = $state('');

	async function run(fn: () => Promise<unknown>, ok = '') {
		try {
			await fn();
			error = '';
			notice = ok;
		} catch (e) {
			error = (e as Error).message;
			notice = '';
		}
		[users, accounts] = await Promise.all([api<User[]>('/users'), api<Account[]>('/accounts')]);
	}
	run(async () => {});

	// Inline editor: only one account is edited at a time, on a draft copy
	type AccountDraft = { id: number; name: string; shared: boolean; member_ids: number[]; transaction_count: number };
	let draft = $state<AccountDraft | null>(null);
	let groups = $derived(groupAccountsByBank(accounts));
	const startEdit = (a: Account) => {
		draft = { id: a.id, name: a.name, shared: a.shared, member_ids: [...a.member_ids], transaction_count: a.transaction_count };
	};
	const saveAccount = async (d: AccountDraft) => {
		draft = null;
		await run(
			() => api(`/accounts/${d.id}`, { method: 'PATCH', body: { name: d.name, shared: d.shared, member_ids: d.member_ids } }),
			t('settings.accountSaved')
		);
	};
	const deleteAccount = (d: AccountDraft) => {
		if (confirm(t('settings.confirmDeleteAccount', { name: d.name, count: d.transaction_count }))) {
			draft = null;
			run(() => api(`/accounts/${d.id}`, { method: 'DELETE' }), t('settings.accountDeleted'));
		}
	};
	const toggleMember = (d: AccountDraft, id: number) => {
		d.member_ids = d.member_ids.includes(id) ? d.member_ids.filter((m) => m !== id) : [...d.member_ids, id];
	};
	const visibility = (a: Account) => {
		if (a.shared) return t('settings.sharedBadge');
		const names = users.filter((u) => a.member_ids.includes(u.id)).map((u) => u.display_name);
		return names.length ? t('settings.privateBadge', { names: names.join(', ') }) : t('settings.privateNone');
	};
</script>

<svelte:head><title>{t('settings.sections.accounts')} · Budgie</title></svelte:head>

<PageHeader title={t('settings.sections.accounts')} backHref="/settings" backLabel={t('nav.settings')} />
{#if error}<div class="error">{error}</div>{/if}
{#if notice}<div class="ok">{notice}</div>{/if}

<section class="card accounts">
	<div class="acc-head">
		<h2>{t('import.accounts')}</h2>
		{#if accounts.length}
			<span class="muted small">
				{t('settings.accountCount', { count: accounts.length })} · {t('settings.bankCount', { count: groups.length })}
			</span>
		{/if}
	</div>
	{#if accounts.length}
		<div class="acc-labels" aria-hidden="true">
			<span class="h-name">{t('common.name')}</span>
			<span class="h-iban">IBAN</span>
			<span class="h-count r">{t('nav.transactions')}</span>
			<span class="h-vis">{t('settings.visibility')}</span>
			<span class="h-bal r">{t('settings.balance')}</span>
		</div>
	{/if}
	{#each groups as g (g.bank)}
		<div class="group">
			<div class="group-head">
				<Landmark size={16} />
				<strong class="truncate" title={g.bank}>{g.bank}</strong>
				<span class="muted small">{g.accounts.length}</span>
			</div>
			{#each g.accounts as a (a.id)}
				<div class="acc-row">
					<strong class="name truncate" title={a.name}>{a.name}</strong>
					<span class="muted small iban">{a.iban ? iban(a.iban) : t('import.noIban')}</span>
					<span class="meta">
						<span class="muted small count">{t('transactions.count', { count: a.transaction_count })}</span>
						<span class="badge vis" class:accent={a.shared} title={visibility(a)}><span class="truncate">{visibility(a)}</span></span>
					</span>
					<span class="amount bal">{a.balance === null ? '–' : money(a.balance)}</span>
					<button
						class="ghost small edit"
						onclick={() => (draft?.id === a.id ? (draft = null) : startEdit(a))}
						aria-label={t('settings.editAccount', { name: a.name })}
						aria-expanded={draft?.id === a.id}
					>
						<Pencil size={16} />
					</button>
				</div>
				{#if draft && draft.id === a.id}
					<div class="editor">
						<div class="editor-body">
							<label>{t('common.name')} <input bind:value={draft.name} /></label>
							<div class="field">
								<span>{t('settings.visibility')}</span>
								<div class="controls">
									<Switch bind:checked={draft.shared}>{t('settings.shared')}</Switch>
									{#if !draft.shared}
										<div class="members">
											<span class="members-hint">{t('settings.visibleFor')}</span>
											{#each users as u (u.id)}
												<Checkbox
													checked={draft.member_ids.includes(u.id)}
													onchange={() => draft && toggleMember(draft, u.id)}
													disabled={u.id === data.me?.id}
												>
													{u.display_name}
												</Checkbox>
											{/each}
										</div>
									{/if}
								</div>
							</div>
						</div>
						<div class="actions">
							<button onclick={() => draft && saveAccount(draft)}>{t('common.save')}</button>
							<button class="secondary" onclick={() => (draft = null)}>{t('common.cancel')}</button>
							<button class="danger del" onclick={() => draft && deleteAccount(draft)}>{t('common.delete')}</button>
						</div>
					</div>
				{/if}
			{/each}
		</div>
	{:else}
		<p class="muted">{t('settings.noAccounts')} <a href="/import">{t('settings.noAccountsLink')}</a></p>
	{/each}
</section>

<p class="muted small new-hint">{t('settings.accountsPage.newAccountsHint')} <a href="/import">{t('settings.accountsPage.toImport')}</a></p>

<style>
	.new-hint {
		margin-top: 0.25rem;
	}
	.accounts {
		container-type: inline-size;
	}
	.acc-head {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 0.25rem 1rem;
		margin-bottom: 0.75rem;
	}
	.acc-head h2 {
		margin: 0;
	}
	.group + .group {
		margin-top: 1rem;
	}
	.group-head {
		display: flex;
		align-items: center;
		gap: 0.45rem;
		padding: 0.3rem 0;
		border-bottom: 1px solid var(--border);
		color: var(--accent-strong);
		min-width: 0;
	}
	.acc-labels,
	.acc-row {
		display: grid;
		grid-template-columns: minmax(0, 1.6fr) minmax(0, 1.2fr) minmax(6.5rem, 0.5fr) minmax(0, 1fr) minmax(7.5rem, 0.6fr) 2rem;
		grid-template-areas: 'name iban count vis bal edit';
		align-items: center;
		gap: 0.5rem 1rem;
		padding: 0.8rem 0.25rem;
	}
	.acc-row {
		border-bottom: 1px solid var(--border);
	}
	.acc-labels {
		padding-block: 0.2rem;
		font-size: 0.75rem;
		font-weight: 600;
		text-transform: uppercase;
		letter-spacing: 0.04em;
		color: var(--muted);
	}
	.r {
		text-align: right;
	}
	.h-name,
	.acc-row .name {
		grid-area: name;
	}
	.h-iban,
	.acc-row .iban {
		grid-area: iban;
	}
	.h-count,
	.acc-row .count {
		grid-area: count;
	}
	.h-vis,
	.acc-row .vis {
		grid-area: vis;
	}
	.h-bal,
	.acc-row .bal {
		grid-area: bal;
	}
	.acc-row .edit {
		grid-area: edit;
	}
	.iban {
		font-variant-numeric: tabular-nums;
		min-width: 0;
		overflow-wrap: anywhere;
	}
	/* On wide rows the meta wrapper dissolves into the grid columns */
	.meta {
		display: contents;
	}
	.count {
		white-space: nowrap;
		text-align: right;
		font-variant-numeric: tabular-nums;
	}
	.bal {
		text-align: right;
		font-weight: 600;
		white-space: nowrap;
		font-variant-numeric: tabular-nums;
	}
	.vis {
		justify-self: start;
		max-width: 100%;
		min-width: 0;
		display: inline-flex;
	}
	.edit {
		width: 2rem;
		height: 2rem;
		padding: 0;
		display: inline-grid;
		place-items: center;
	}
	.edit[aria-expanded='true'] {
		color: var(--accent-strong);
	}
	.editor {
		display: grid;
		gap: 1.25rem;
		padding: 1.25rem 1.5rem;
		border: 1px solid var(--border);
		border-radius: var(--radius-sm);
		background: var(--surface);
		margin: 0.5rem 0 0.75rem;
	}
	/* Two-column responsive body; collapses to one column when narrow */
	.editor-body {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(min(18rem, 100%), 1fr));
		gap: 1.25rem 2rem;
		align-items: start;
		max-width: 56rem;
	}
	.editor-body input {
		width: 100%;
		box-sizing: border-box;
	}
	/* Controls keep normal text size, not the muted .field label style */
	.controls {
		display: grid;
		gap: 0.75rem;
		justify-items: start;
		color: var(--text);
		font-size: 0.9rem;
		font-weight: 400;
		text-transform: none;
		letter-spacing: normal;
	}
	.members {
		display: grid;
		gap: 0.5rem;
	}
	.members-hint {
		color: var(--muted);
		font-size: 0.8rem;
	}
	.editor .actions {
		display: flex;
		flex-wrap: wrap;
		gap: 0.6rem;
		border-top: 1px solid var(--border);
		padding-top: 1rem;
		margin-top: 0.25rem;
	}
	.actions .del {
		margin-left: auto;
	}
	/* Narrow card: name + edit, full IBAN, then count/badge left and balance right */
	@container (max-width: 640px) {
		.acc-labels {
			display: none;
		}
		.acc-row {
			grid-template-columns: minmax(0, 1fr) auto;
			grid-template-areas:
				'name edit'
				'iban iban'
				'meta bal';
			gap: 0.2rem 0.75rem;
		}
		.acc-row .edit {
			justify-self: end;
		}
		.acc-row .meta {
			grid-area: meta;
			display: flex;
			align-items: center;
			gap: 0.2rem 0.6rem;
			min-width: 0;
		}
		.acc-row .count {
			flex: none;
			text-align: left;
		}
		.acc-row .bal {
			justify-self: end;
		}
		.vis {
			flex: 0 1 auto;
		}
	}
</style>
