<!--
	One bank as a card: name, status and actions on top, its accounts below.
-->
<script lang="ts">
	import type { Snippet } from 'svelte';
	import AccountRow from '#lib/accounts/AccountRow.svelte';
	import type { Account, User } from '#lib/types.ts';
	import Banknote from '@lucide/svelte/icons/banknote';
	import Landmark from '@lucide/svelte/icons/landmark';

	let {
		title,
		accounts,
		users,
		empty = '',
		status,
		actions
	}: {
		title: string;
		accounts: Account[];
		users: User[];
		/** Hint shown while there are no accounts */
		empty?: string;
		status: Snippet;
		actions: Snippet;
	} = $props();

	const Icon = $derived(accounts.length && accounts.every((a) => a.is_cash) ? Banknote : Landmark);
</script>

<section class="card bank" aria-label={title}>
	<div class="head">
		<span class="icon"><Icon size={20} /></span>
		<div class="info">
			<h2 class="break-anywhere">{title}</h2>
			{@render status()}
		</div>
		<div class="actions">{@render actions()}</div>
	</div>
	{#each accounts as a (a.id)}
		<AccountRow account={a} {users} />
	{:else}
		{#if empty}<p class="muted small none">{empty}</p>{/if}
	{/each}
</section>

<style>
	.bank {
		container: bank / inline-size;
		padding: 0;
		overflow: hidden;
	}
	.head {
		display: flex;
		align-items: center;
		gap: 0.85rem;
		padding: 1rem 1.25rem;
	}
	.icon {
		display: grid;
		place-items: center;
		width: 2.5rem;
		height: 2.5rem;
		flex: none;
		border-radius: 12px;
		background: var(--accent-soft);
		color: var(--accent-strong);
	}
	.info {
		flex: 1;
		min-width: 0;
		display: flex;
		flex-direction: column;
		gap: 0.1rem;
		overflow-wrap: anywhere;
	}
	h2 {
		margin: 0;
		font-size: 1.05rem;
	}
	.actions {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		flex: none;
	}
	.actions :global(button:not(.icon)) {
		min-height: 2.75rem;
	}
	.none {
		margin: 0;
		padding: 0.85rem 1.25rem;
		border-top: 1px solid var(--border);
	}
	/* Narrow cards: the main action becomes a round icon button, its label stays for screen readers */
	@container bank (max-width: 560px) {
		.head {
			gap: 0.65rem;
			padding-inline: 1rem;
		}
		.actions {
			gap: 0.2rem;
		}
		.actions :global(button.main) {
			width: 2.75rem;
			padding: 0;
		}
		.actions :global(button.main span) {
			position: absolute;
			width: 1px;
			height: 1px;
			overflow: hidden;
			clip: rect(0, 0, 0, 0);
			white-space: nowrap;
		}
		.none {
			padding-inline: 1rem;
		}
	}
</style>
