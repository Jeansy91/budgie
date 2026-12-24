<!--
	One account as a link to its detail page. On narrow cards the visibility text takes the place of the IBAN.
-->
<script lang="ts">
	import { memberNames } from '#lib/accounts/accounts.ts';
	import { iban, money } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import type { Account, User } from '#lib/types.ts';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';

	let { account, users }: { account: Account; users: User[] } = $props();

	const visibility = $derived.by(() => {
		if (account.shared) return t('accountsPage.shared');
		const names = memberNames(account, users);
		return names.length ? t('accountsPage.privateFor', { names: names.join(', ') }) : t('accountsPage.private');
	});
</script>

<a class="row-link" href="/accounts/{account.id}" aria-label={t('accountsPage.open', { name: account.name })}>
	<span class="who">
		<strong class="clamp-2" title={account.name}>{account.name}</strong>
		<span class="muted small iban">{account.iban ? iban(account.iban) : account.is_cash ? '' : t('accountsPage.noIban')}</span>
		<span class="muted small under truncate">{visibility}</span>
	</span>
	<span class="badge vis" class:accent={account.shared} title={visibility}><span class="truncate">{visibility}</span></span>
	<span class="amount">{account.balance === null ? '–' : money(account.balance, account.currency)}</span>
	<ChevronRight size={18} class="chev" />
</a>

<style>
	.row-link {
		display: grid;
		grid-template-columns: minmax(0, 1fr) minmax(0, max-content) minmax(7rem, max-content) auto;
		align-items: center;
		gap: 0.75rem 1rem;
		min-height: 3.5rem;
		padding: 0.65rem 1.25rem;
		border-top: 1px solid var(--border);
		color: inherit;
		text-decoration: none;
	}
	.row-link:hover {
		background: var(--surface-2);
	}
	.row-link:focus-visible {
		box-shadow: inset var(--ring);
	}
	.who {
		display: flex;
		flex-direction: column;
		min-width: 0;
		overflow-wrap: anywhere;
	}
	.iban {
		font-variant-numeric: tabular-nums;
	}
	.under {
		display: none;
	}
	.vis {
		max-width: 16rem;
		min-width: 0;
	}
	.amount {
		font-weight: 650;
	}
	.row-link :global(.chev) {
		color: var(--faint);
	}
	@container bank (max-width: 560px) {
		.row-link {
			grid-template-columns: minmax(0, 1fr) auto auto;
			gap: 0.5rem 0.6rem;
			padding-inline: 1rem;
		}
		.iban,
		.vis {
			display: none;
		}
		.under {
			display: block;
		}
	}
</style>
