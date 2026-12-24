<!--
	Dialog to edit a merchant account, or to add a further one of a kind.
-->
<script lang="ts">
	import { untrack } from 'svelte';
	import { createMerchant, updateMerchant } from '#lib/api.ts';
	import { MERCHANT_KIND_INFO } from '#lib/merchants/kinds.ts';
	import { Modal } from '#lib/ui/index.ts';
	import { dateTime, day } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import type { MerchantAccount, MerchantKind } from '#lib/types.ts';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';

	let {
		kind,
		merchant,
		suggestedName = '',
		onsaved,
		onclose
	}: {
		kind: MerchantKind;
		/** null: create a new account */
		merchant: MerchantAccount | null;
		suggestedName?: string;
		onsaved: () => void;
		onclose: () => void;
	} = $props();

	let name = $state(untrack(() => merchant?.name ?? suggestedName));
	let pattern = $state(untrack(() => merchant?.match_pattern ?? MERCHANT_KIND_INFO[kind].defaultPattern));
	let busy = $state(false);
	let error = $state('');

	async function save(e: SubmitEvent) {
		e.preventDefault();
		busy = true;
		error = '';
		const body = { name: name.trim(), match_pattern: pattern.trim() };
		try {
			if (merchant) await updateMerchant(merchant.id, body);
			else await createMerchant({ kind, ...body });
			onsaved();
			onclose();
		} catch (err) {
			error = (err as Error).message;
		} finally {
			busy = false;
		}
	}
</script>

<Modal
	open
	title={merchant ? t('accountsPage.shops.editTitle', { name: merchant.name }) : t(`merchants.add.${kind}`)}
	backdropClose={false}
	{onclose}
>
	<form id="merchant-form" onsubmit={save}>
		{#if error}<div class="error" role="alert">{error}</div>{/if}
		{#if merchant}
			<p class="muted small stats">
				<span>{t('merchants.stats.orders', { count: merchant.orders_count })}</span>
				<span>{t('merchants.stats.linked', { count: merchant.linked_count })}</span>
				{#if merchant.suggested_count > 0}
					<span>{t('merchants.stats.suggested', { count: merchant.suggested_count })}</span>
				{/if}
				{#if merchant.first_order_date && merchant.last_order_date}
					<span>{t('merchants.stats.period', { from: day(merchant.first_order_date), to: day(merchant.last_order_date) })}</span>
				{/if}
				<span>
					{merchant.last_import_at
						? t('merchants.stats.lastImport', { when: dateTime(merchant.last_import_at) })
						: t('merchants.stats.neverImported')}
				</span>
			</p>
		{/if}
		<label>
			{t('merchants.nameLabel')}
			<input bind:value={name} maxlength="100" required />
		</label>
		<details>
			<summary><ChevronRight size={14} /> {t('merchants.advanced')}</summary>
			<label>
				{t('merchants.patternLabel')}
				<input bind:value={pattern} maxlength="255" spellcheck="false" autocomplete="off" class="mono" />
			</label>
			<p class="muted small">{t('merchants.patternHint', { pattern: MERCHANT_KIND_INFO[kind].defaultPattern })}</p>
		</details>
	</form>
	{#snippet footer()}
		<button type="button" class="ghost" onclick={onclose}>{t('common.cancel')}</button>
		<button form="merchant-form" disabled={busy || !name.trim()}>{merchant ? t('common.save') : t('common.add')}</button>
	{/snippet}
</Modal>

<style>
	form {
		display: flex;
		flex-direction: column;
		gap: 0.85rem;
	}
	.error,
	p {
		margin: 0;
	}
	.stats {
		display: flex;
		flex-wrap: wrap;
		gap: 0 0.9rem;
	}
	input {
		width: 100%;
		min-width: 0;
	}
	.mono {
		font-family: ui-monospace, 'SF Mono', 'Cascadia Mono', Menlo, Consolas, monospace;
		font-size: 0.85rem;
	}
	summary {
		display: flex;
		align-items: center;
		gap: 0.3rem;
		min-height: 2.75rem;
		cursor: pointer;
		font-size: 0.85rem;
		font-weight: 600;
		color: var(--muted);
		list-style: none;
	}
	summary::-webkit-details-marker {
		display: none;
	}
	details[open] summary :global(svg) {
		transform: rotate(90deg);
	}
	details p {
		margin-top: 0.4rem;
	}
</style>
