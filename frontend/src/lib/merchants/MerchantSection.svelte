<!--
	"Shops and payment services" of the accounts page: one row per merchant account (Amazon, PayPal),
	and one for a kind without an account yet, with upload, review link, edit and delete.
-->
<script lang="ts">
	import { deleteMerchant, getMerchantReview } from '#lib/api.ts';
	import { MERCHANT_KIND_INFO } from '#lib/merchants/kinds.ts';
	import { merchantRows, nextMerchantName, type MerchantRow } from '#lib/merchants/merchants.ts';
	import MerchantEdit from '#lib/merchants/MerchantEdit.svelte';
	import MerchantUpload from '#lib/merchants/MerchantUpload.svelte';
	import { ActionMenu, Modal } from '#lib/ui/index.ts';
	import { day } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import type { MerchantAccount, MerchantKind } from '#lib/types.ts';
	import ShoppingBag from '@lucide/svelte/icons/shopping-bag';
	import Wallet from '@lucide/svelte/icons/wallet';
	import Upload from '@lucide/svelte/icons/upload';
	import Ellipsis from '@lucide/svelte/icons/ellipsis';

	let {
		merchants,
		loaded,
		onchanged
	}: {
		merchants: MerchantAccount[];
		loaded: boolean;
		onchanged: () => void;
	} = $props();

	const ICONS: Record<MerchantKind, typeof Wallet> = { amazon: ShoppingBag, paypal: Wallet };

	const rows = $derived(merchantRows(merchants));

	// Open items per account; from the review endpoint, which also knows the open orders
	let pending = $state<Record<number, number>>({});
	let countsSeq = 0;
	$effect(() => {
		const ids = merchants.map((m) => m.id);
		const seq = ++countsSeq;
		for (const id of ids) {
			getMerchantReview(id)
				.then((r) => {
					if (seq === countsSeq) pending[id] = r.suggestions_count + r.open_orders_count;
				})
				.catch(() => {}); // the link is optional
		}
	});

	let upload = $state<{ kind: MerchantKind; merchant: MerchantAccount | null } | null>(null);
	let edit = $state<{ kind: MerchantKind; merchant: MerchantAccount | null } | null>(null);
	let removeFor = $state<MerchantAccount | null>(null);
	let removeError = $state('');
	let busy = $state(false);

	/** From the "add" menu: upload for the first account of a kind, a further one is named first. */
	export function add(kind: MerchantKind) {
		if (merchants.some((m) => m.kind === kind)) edit = { kind, merchant: null };
		else upload = { kind, merchant: null };
	}

	let menu = $state<{ anchor: HTMLElement; merchant: MerchantAccount } | null>(null);
	const menuItems = $derived.by(() => {
		const m = menu?.merchant;
		if (!m) return [];
		return [
			{ label: t('merchants.edit'), onselect: () => (edit = { kind: m.kind, merchant: m }) },
			{
				label: t('common.delete'),
				danger: true,
				onselect: () => {
					removeError = '';
					removeFor = m;
				}
			}
		];
	});

	function toggleMenu(e: MouseEvent, merchant: MerchantAccount) {
		menu = menu?.merchant.id === merchant.id ? null : { anchor: e.currentTarget as HTMLElement, merchant };
	}

	async function remove() {
		if (!removeFor) return;
		busy = true;
		try {
			await deleteMerchant(removeFor.id);
			removeFor = null;
			onchanged();
		} catch (e) {
			removeError = (e as Error).message;
		} finally {
			busy = false;
		}
	}

	const meta = ({ kind, merchant }: MerchantRow) => {
		if (!merchant?.last_import_at) return t('accountsPage.shops.noFile');
		return [
			t(`accountsPage.shops.count.${kind}`, { count: merchant.orders_count }),
			t('accountsPage.shops.lastImport', { when: day(merchant.last_import_at.slice(0, 10)) })
		].join(', ');
	};
</script>

<section class="shops" aria-labelledby="shops-title">
	<h2 id="shops-title">{t('accountsPage.shops.title')}</h2>
	<p class="muted small">{t('accountsPage.shops.hint')}</p>

	{#if loaded}
		<ul class="card">
			{#each rows as row (row.merchant?.id ?? row.kind)}
				{@const m = row.merchant}
				{@const name = m?.name ?? MERCHANT_KIND_INFO[row.kind].name}
				{@const Icon = ICONS[row.kind]}
				<li>
					<span class="icon">
						<Icon size={20} />
					</span>
					<span class="who">
						<strong>{name}</strong>
						<span class="muted small">{meta(row)}</span>
					</span>
					{#if m && pending[m.id] > 0}
						<a class="pill" href="/transactions/review/{m.id}">{t('accountsPage.shops.toReview', { count: pending[m.id] })}</a>
					{/if}
					<span class="actions">
						<button
							type="button"
							class="secondary main"
							aria-label={t('accountsPage.shops.uploadFor', { name })}
							onclick={() => (upload = { kind: row.kind, merchant: m })}
						>
							<Upload size={18} /> <span>{t('accountsPage.upload')}</span>
						</button>
						{#if m}
							<button
								type="button"
								class="ghost icon"
								aria-label={t('accountsPage.shops.more', { name })}
								aria-haspopup="menu"
								aria-expanded={menu?.merchant.id === m.id}
								onclick={(e) => toggleMenu(e, m)}
							>
								<Ellipsis size={20} />
							</button>
						{:else}
							<span class="spacer"></span>
						{/if}
					</span>
				</li>
			{/each}
		</ul>
	{/if}
</section>

<ActionMenu anchor={menu?.anchor ?? null} items={menuItems} label={menu?.merchant.name ?? ''} onclose={() => (menu = null)} />

{#if upload}
	<MerchantUpload kind={upload.kind} merchant={upload.merchant} onimported={onchanged} onclose={() => (upload = null)} />
{/if}

{#if edit}
	<MerchantEdit
		kind={edit.kind}
		merchant={edit.merchant}
		suggestedName={nextMerchantName(edit.kind, merchants)}
		onsaved={onchanged}
		onclose={() => (edit = null)}
	/>
{/if}

<Modal open={removeFor !== null} title={t('accountsPage.shops.deleteTitle')} width="26rem" onclose={() => (removeFor = null)}>
	{#if removeError}<div class="error" role="alert">{removeError}</div>{/if}
	<p class="plain break-anywhere">{t('merchants.deleteConfirm', { name: removeFor?.name ?? '' })}</p>
	{#snippet footer()}
		<button type="button" class="ghost" onclick={() => (removeFor = null)}>{t('common.cancel')}</button>
		<button type="button" class="danger-solid" disabled={busy} onclick={remove}>{t('merchants.deleteYes')}</button>
	{/snippet}
</Modal>

<style>
	.shops {
		margin-top: 1.75rem;
	}
	h2 {
		margin: 0 0 0.2rem;
		font-size: 1.1rem;
	}
	.shops > p {
		margin: 0 0 0.75rem;
	}
	ul {
		container: shops / inline-size;
		list-style: none;
		margin: 0;
		padding: 0;
	}
	li {
		display: grid;
		grid-template-columns: auto minmax(0, 1fr) auto auto;
		grid-template-areas: 'icon who pill actions';
		align-items: center;
		gap: 0.25rem 0.85rem;
		padding: 0.75rem 1.25rem;
	}
	li + li {
		border-top: 1px solid var(--border);
	}
	.icon {
		grid-area: icon;
		display: grid;
		color: var(--accent-strong);
	}
	.who {
		grid-area: who;
		display: flex;
		flex-direction: column;
		min-width: 0;
		overflow-wrap: anywhere;
	}
	/* Amber pill: there is something to review */
	.pill {
		grid-area: pill;
		padding: 0.35rem 0.8rem;
		border-radius: 999px;
		background: var(--warn-soft);
		color: var(--warn);
		font-weight: 650;
		font-size: 0.82rem;
		text-decoration: none;
		white-space: nowrap;
	}
	.pill:hover {
		filter: brightness(0.96);
	}
	.actions {
		grid-area: actions;
		display: flex;
		align-items: center;
		gap: 0.4rem;
	}
	.main {
		min-height: 2.75rem;
	}
	.spacer {
		width: 2.4rem;
	}
	.plain {
		margin: 0;
	}
	button.danger-solid {
		background: var(--expense);
		box-shadow: none;
	}
	@container shops (max-width: 560px) {
		li {
			grid-template-columns: auto minmax(0, 1fr) auto;
			grid-template-areas:
				'icon who actions'
				'. pill actions';
			column-gap: 0.65rem;
			padding-inline: 1rem;
		}
		.pill {
			justify-self: start;
		}
		.actions {
			gap: 0.2rem;
		}
		.main {
			width: 2.75rem;
			padding: 0;
		}
		.main span {
			display: none;
		}
	}
</style>
