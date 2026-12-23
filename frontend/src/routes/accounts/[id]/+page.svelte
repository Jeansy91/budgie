<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { api } from '#lib/api.ts';
	import { Checkbox, PageHeader, Switch } from '#lib/ui/index.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import { dateTime, iban, money } from '#lib/format.ts';
	import type { Account, BankConnection, User } from '#lib/types.ts';
	import CircleAlert from '@lucide/svelte/icons/circle-alert';

	let { data } = $props();

	let account = $state<Account | null>(null);
	let connection = $state<BankConnection | null>(null);
	let users = $state<User[]>([]);
	let loaded = $state(false);
	let error = $state('');
	let notice = $state('');
	let busy = $state(false);
	let confirmingDelete = $state(false);

	// Editable copy; the account itself stays as loaded until saved
	let draft = $state({ name: '', shared: true, member_ids: [] as number[] });

	async function load() {
		try {
			const [accounts, u] = await Promise.all([api<Account[]>('/accounts'), api<User[]>('/users')]);
			users = u;
			account = accounts.find((a) => String(a.id) === page.params.id) ?? null;
			if (account) {
				draft = { name: account.name, shared: account.shared, member_ids: [...account.member_ids] };
				// The connection details are optional: a failure only hides the card
				connection = account.bank_connection_id
					? ((await api<BankConnection[]>('/fints/connections').catch(() => [])).find((c) => c.id === account!.bank_connection_id) ?? null)
					: null;
			}
		} catch (e) {
			error = (e as Error).message;
		}
		loaded = true;
	}
	load();

	const toggleMember = (id: number) => {
		draft.member_ids = draft.member_ids.includes(id) ? draft.member_ids.filter((m) => m !== id) : [...draft.member_ids, id];
	};

	async function save(e: SubmitEvent) {
		e.preventDefault();
		if (!account) return;
		busy = true;
		try {
			await api(`/accounts/${account.id}`, {
				method: 'PATCH',
				body: { name: draft.name, shared: draft.shared, member_ids: draft.member_ids }
			});
			error = '';
			notice = t('accountsPage.accountSaved');
			await load();
		} catch (err) {
			error = (err as Error).message;
			notice = '';
		}
		busy = false;
	}

	async function remove() {
		if (!account) return;
		busy = true;
		try {
			await api(`/accounts/${account.id}`, { method: 'DELETE' });
			await goto('/accounts');
		} catch (err) {
			error = (err as Error).message;
			notice = '';
			confirmingDelete = false;
		}
		busy = false;
	}

	let otherAccounts = $derived(connection ? connection.accounts.filter((a) => a.id !== account?.id).length : 0);
</script>

<svelte:head><title>{account?.name ?? t('accountsPage.title')} · Budgie</title></svelte:head>

{#if account}
	<PageHeader
		title={account.name}
		backHref="/accounts"
		backLabel={t('accountsPage.title')}
		subtitle={[account.bank, account.iban ? iban(account.iban) : account.is_cash ? '' : t('accountsPage.noIban')]
			.filter(Boolean)
			.join(' · ')}
	/>
	{#if error}<div class="error">{error}</div>{/if}
	{#if notice}<div class="ok">{notice}</div>{/if}

	<div class="grid">
		<div class="col">
			<form class="card" onsubmit={save}>
				<h2>{t('accountsPage.detail.general')}</h2>
				<label>
					{t('common.name')}
					<input class="name" bind:value={draft.name} required />
				</label>
				<div class="field">
					<span class="field-label">{t('accountsPage.visibility')}</span>
					<Switch bind:checked={draft.shared}>{t('accountsPage.visibleToAll')}</Switch>
					{#if !draft.shared}
						<div class="members">
							<span class="muted small">{t('accountsPage.visibleFor')}</span>
							{#each users as u (u.id)}
								<Checkbox
									checked={u.id === data.me?.id || draft.member_ids.includes(u.id)}
									onchange={() => toggleMember(u.id)}
									disabled={u.id === data.me?.id}
								>
									{u.display_name}
								</Checkbox>
							{/each}
						</div>
					{/if}
				</div>
				<div class="actions">
					<button disabled={busy || !draft.name.trim()}>{t('common.save')}</button>
				</div>
			</form>

			<section class="card danger-card">
				<h2>{t('accountsPage.detail.deleteTitle')}</h2>
				<p class="muted small">
					{t(account.is_cash ? 'accountsPage.detail.deleteTextCash' : 'accountsPage.detail.deleteText', {
						count: account.transaction_count
					})}
				</p>
				{#if confirmingDelete}
					<p class="confirm"><CircleAlert size={16} /> {t('accountsPage.detail.deleteConfirm')}</p>
					<div class="actions">
						<button class="danger" onclick={remove} disabled={busy}>{t('accountsPage.detail.deleteYes')}</button>
						<button type="button" class="secondary" onclick={() => (confirmingDelete = false)} disabled={busy}>{t('common.cancel')}</button>
					</div>
				{:else}
					<button class="danger" onclick={() => (confirmingDelete = true)}>{t('accountsPage.detail.deleteButton')}</button>
				{/if}
			</section>
		</div>

		<div class="col">
			<section class="card">
				<h2>{t('accountsPage.detail.stats')}</h2>
				<dl>
					<div>
						<dt>{t('accountsPage.balance')}</dt>
						<dd class="amount big">{account.balance === null ? '–' : money(account.balance, account.currency)}</dd>
					</div>
					<div>
						<dt>{t('nav.transactions')}</dt>
						<dd class="big">{account.transaction_count}</dd>
					</div>
				</dl>
				<a href="/transactions?account_id={account.id}">{t('accountsPage.detail.viewTransactions')}</a>
			</section>

			{#if connection}
				<section class="card">
					<h2>{t('accountsPage.detail.bankAccess')}</h2>
					<dl class="facts">
						<div>
							<dt>{t('bank.bank')}</dt>
							<dd class="break-anywhere">{connection.name}</dd>
						</div>
						<div>
							<dt>{t('bank.loginName')}</dt>
							<dd>••••{connection.login_hint}</dd>
						</div>
						{#if connection.tan_mechanism_name}
							<div>
								<dt>{t('bank.tanMechanism')}</dt>
								<dd class="break-anywhere">{connection.tan_mechanism_name}</dd>
							</div>
						{/if}
						<div>
							<dt>{t('accountsPage.detail.lastSync')}</dt>
							<dd>{connection.last_sync_at ? dateTime(connection.last_sync_at) : t('bank.never')}</dd>
						</div>
					</dl>
					<p class="muted small">
						{connection.auto_sync_enabled
							? t('accountsPage.detail.autoSync', { every: t('bank.auto.every', { hours: connection.auto_sync_interval_hours }) })
							: t('accountsPage.detail.autoSyncOff')}
						<br />
						{t('accountsPage.detail.otherAccounts', { count: otherAccounts })}
					</p>
					<a href="/accounts">{t('accountsPage.detail.manage')}</a>
				</section>
			{/if}
		</div>
	</div>
{:else if loaded}
	<PageHeader title={t('accountsPage.title')} backHref="/accounts" backLabel={t('accountsPage.title')} />
	<div class="error"><CircleAlert size={18} /> <span class="break-anywhere">{error || t('accountsPage.detail.notFound')}</span></div>
{/if}

<style>
	.grid {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: 0 1.5rem;
		align-items: start;
		max-width: 64rem;
	}
	@media (min-width: 900px) {
		.grid {
			grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr);
		}
	}
	.col {
		min-width: 0;
	}
	form.card {
		display: grid;
		gap: 1.1rem;
	}
	h2 {
		margin-bottom: 0.5rem;
	}
	form h2 {
		margin: 0;
	}
	label {
		display: grid;
		gap: 0.35rem;
		font-size: 0.85rem;
		color: var(--muted);
		font-weight: 600;
	}
	.name {
		width: 100%;
		font-weight: 400;
		color: var(--text);
	}
	.field {
		display: grid;
		gap: 0.6rem;
		justify-items: start;
	}
	.field-label {
		font-size: 0.85rem;
		color: var(--muted);
		font-weight: 600;
	}
	.members {
		display: grid;
		gap: 0.5rem;
	}
	.actions {
		display: flex;
		flex-wrap: wrap;
		gap: 0.6rem;
	}
	.danger-card {
		border-color: color-mix(in srgb, var(--expense) 35%, var(--border));
	}
	.danger-card h2 {
		color: var(--expense);
	}
	.danger-card p {
		margin: 0 0 0.9rem;
	}
	.confirm {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		color: var(--expense);
		font-weight: 600;
		font-size: 0.9rem;
	}
	dl {
		margin: 0 0 0.9rem;
	}
	dt {
		font-size: 0.75rem;
		font-weight: 600;
		text-transform: uppercase;
		letter-spacing: 0.04em;
		color: var(--muted);
	}
	dd {
		margin: 0;
	}
	.big {
		font-size: 1.5rem;
		font-weight: 700;
		letter-spacing: -0.02em;
	}
	dl:not(.facts) {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(8rem, 1fr));
		gap: 0.75rem;
	}
	dl:not(.facts) > div {
		padding: 0.75rem 1rem;
		border-radius: var(--radius-sm);
		background: var(--surface-2);
	}
	dl:not(.facts) .amount {
		text-align: left;
	}
	.facts {
		display: grid;
		gap: 0.6rem;
	}
</style>
