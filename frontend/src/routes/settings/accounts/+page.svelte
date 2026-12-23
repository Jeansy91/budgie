<script lang="ts">
	import { api } from '#lib/api.ts';
	import { PageHeader } from '#lib/ui/index.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import type { Account, User } from '#lib/types.ts';
	import { iban, money } from '#lib/format.ts';
	import { groupAccountsByBank } from '#lib/accounts.ts';
	import Landmark from '@lucide/svelte/icons/landmark';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';

	let users = $state<User[]>([]);
	let accounts = $state<Account[]>([]);
	let error = $state('');

	Promise.all([api<User[]>('/users'), api<Account[]>('/accounts')])
		.then(([u, a]) => {
			users = u;
			accounts = a;
		})
		.catch((e) => (error = e.message));

	let groups = $derived(groupAccountsByBank(accounts));
	const visibility = (a: Account) => {
		if (a.shared) return t('settings.sharedBadge');
		const names = users.filter((u) => a.member_ids.includes(u.id)).map((u) => u.display_name);
		return names.length ? t('settings.privateBadge', { names: names.join(', ') }) : t('settings.privateNone');
	};
</script>

<svelte:head><title>{t('settings.sections.accounts')} · Budgie</title></svelte:head>

<PageHeader title={t('settings.sections.accounts')} backHref="/settings" backLabel={t('nav.settings')} />
{#if error}<div class="error">{error}</div>{/if}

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
				<a class="acc-row" href="/settings/accounts/{a.id}" aria-label={t('settings.accountsPage.open', { name: a.name })}>
					<strong class="name truncate" title={a.name}>{a.name}</strong>
					<span class="muted small iban">{a.iban ? iban(a.iban) : a.is_cash ? '' : t('import.noIban')}</span>
					<span class="meta">
						<span class="muted small count">{t('transactions.count', { count: a.transaction_count })}</span>
						<span class="badge vis" class:accent={a.shared} title={visibility(a)}><span class="truncate">{visibility(a)}</span></span>
					</span>
					<span class="amount bal">{a.balance === null ? '–' : money(a.balance)}</span>
					<span class="chev"><ChevronRight size={18} /></span>
				</a>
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
		grid-template-areas: 'name iban count vis bal chev';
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
	.acc-row .chev {
		grid-area: chev;
		display: grid;
		color: var(--faint);
	}
	a.acc-row {
		color: inherit;
		text-decoration: none;
	}
	a.acc-row:hover {
		background: var(--surface-2);
	}
	a.acc-row:hover .chev {
		color: var(--accent-strong);
	}
	a.acc-row:focus-visible {
		outline: none;
		box-shadow: var(--ring);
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
	/* Narrow card: name + chevron, full IBAN, then count/badge left and balance right */
	@container (max-width: 640px) {
		.acc-labels {
			display: none;
		}
		.acc-row {
			grid-template-columns: minmax(0, 1fr) auto;
			grid-template-areas:
				'name chev'
				'iban iban'
				'meta bal';
			gap: 0.2rem 0.75rem;
		}
		.acc-row .chev {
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
