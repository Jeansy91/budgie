<!--
	The avatar in the header of the transaction details: a button that opens the logo editor.
-->
<script lang="ts">
	import Pencil from '@lucide/svelte/icons/pencil';
	import { t } from '#lib/i18n/index.svelte.ts';
	import LogoEditor from '#lib/payees/LogoEditor.svelte';
	import PayeeAvatar from '#lib/payees/PayeeAvatar.svelte';
	import type { Transaction } from '#lib/types.ts';

	let { tx }: { tx: Pick<Transaction, 'custom_name' | 'linked_merchant' | 'payee' | 'booking_text' | 'purpose'> } = $props();

	let editing = $state(false);
</script>

<button type="button" class="logo-button" aria-label={t('payeeLogo.edit')} title={t('payeeLogo.edit')} onclick={() => (editing = true)}>
	<PayeeAvatar {tx} large />
	<span class="pencil" aria-hidden="true"><Pencil size={11} /></span>
</button>
{#if editing}
	<LogoEditor {tx} onclose={() => (editing = false)} />
{/if}

<style>
	.logo-button {
		position: relative;
		flex: none;
		padding: 0;
		background: none;
		box-shadow: none;
		border-radius: 14px;
		color: inherit;
	}
	.logo-button:hover {
		filter: none;
		box-shadow: none;
	}
	.logo-button:focus-visible {
		box-shadow: var(--ring);
	}
	.pencil {
		position: absolute;
		right: -0.3rem;
		bottom: -0.3rem;
		display: grid;
		place-items: center;
		width: 1.15rem;
		height: 1.15rem;
		border-radius: 999px;
		background: var(--surface);
		border: 1px solid var(--border);
		color: var(--muted);
		opacity: 0;
		transition: opacity 0.15s;
	}
	.logo-button:hover .pencil,
	.logo-button:focus-visible .pencil {
		opacity: 1;
	}
	/* Touch screens have no hover: the hint is always there */
	@media (hover: none) {
		.pencil {
			opacity: 1;
		}
	}
</style>
