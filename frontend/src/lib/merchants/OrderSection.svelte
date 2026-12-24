<!--
	"Merchant orders" section of the transaction panel: the orders linked to (or suggested for)
	the transaction, and the search to link one by hand.
	The panel keeps this component mounted while the transaction is loading, so that links and
	merchants are requested independently of it and searches survive a switch as before.
-->
<script lang="ts">
	import { onDestroy, onMount } from 'svelte';
	import { confirmOrderLink, linkOrder, listMerchants, removeOrderLink, searchMerchantOrders, transactionOrders } from '#lib/api.ts';
	import { Popover } from '#lib/ui/index.ts';
	import { MERCHANT_KIND_INFO } from '#lib/merchants/kinds.ts';
	import { orderSearchAmount, orderSectionTitleKey, showOrderSection, sortLinks } from '#lib/merchants/merchants.ts';
	import { day, money } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import type { MerchantOrderSummary, TransactionDetail, TransactionOrderLink } from '#lib/types.ts';
	import X from '@lucide/svelte/icons/x';
	import Check from '@lucide/svelte/icons/check';
	import Package from '@lucide/svelte/icons/package';
	import Search from '@lucide/svelte/icons/search';

	let {
		id,
		tx,
		onlinked,
		onerror
	}: {
		id: number;
		/** null while the transaction is loading */
		tx: TransactionDetail | null;
		/** The links were changed by the user */
		onlinked: (links: TransactionOrderLink[]) => void;
		/** Show a problem in the panel; an empty text clears it */
		onerror: (message: string) => void;
	} = $props();

	let links = $state<TransactionOrderLink[]>([]);
	let merchantIds = $state<number[]>([]);
	let searchOpen = $state(false);
	let searchAnchor = $state<HTMLElement>();
	let query = $state('');
	let found = $state<MerchantOrderSummary[]>([]);
	let searching = $state(false);
	let searchTimer: ReturnType<typeof setTimeout> | undefined;
	let searchSeq = 0;
	let orderSection = $derived(tx ? showOrderSection(tx, links, merchantIds.length) : false);

	$effect(() => {
		void id;
		links = [];
		searchOpen = false;
		// A pending or running search belongs to the previous transaction
		clearTimeout(searchTimer);
		searchSeq++;
		searching = false;
		loadLinks();
	});

	onDestroy(() => clearTimeout(searchTimer));

	onMount(() => {
		listMerchants()
			.then((m) => (merchantIds = m.map((x) => x.id)))
			.catch(() => {});
	});

	async function loadLinks() {
		const forId = id;
		try {
			const res = await transactionOrders(forId);
			if (forId === id) links = sortLinks(res);
		} catch {
			// The order section is optional; the rest of the panel keeps working
		}
	}

	async function orderAction(fn: () => Promise<unknown>) {
		const forId = id;
		try {
			await fn();
			await loadLinks();
			// The user switched to another transaction: links and messages are not for it
			if (forId !== id) return;
			onlinked(links);
			onerror('');
		} catch (e) {
			if (forId === id) onerror((e as Error).message);
		}
	}

	const confirmLink = (l: TransactionOrderLink) => orderAction(() => confirmOrderLink(l.link_id));
	const dropLink = (l: TransactionOrderLink) => orderAction(() => removeOrderLink(l.link_id));

	async function runSearch() {
		if (!tx) return;
		const seq = ++searchSeq;
		searching = true;
		const q = query.trim();
		// Without a search text, offer the orders with the same amount
		const params = q ? { q, limit: 20 } : { amount: orderSearchAmount(tx.amount), limit: 20 };
		try {
			const lists = await Promise.all(merchantIds.map((m) => searchMerchantOrders(m, params)));
			if (seq !== searchSeq) return;
			found = lists.flat().sort((a, b) => b.order_date.localeCompare(a.order_date));
		} catch (e) {
			if (seq === searchSeq) onerror((e as Error).message);
		} finally {
			if (seq === searchSeq) searching = false;
		}
	}

	function toggleSearch() {
		searchOpen = !searchOpen;
		if (!searchOpen) return;
		query = '';
		found = [];
		runSearch();
	}

	function onQuery() {
		clearTimeout(searchTimer);
		searchTimer = setTimeout(runSearch, 250);
	}

	const pickOrder = (o: MerchantOrderSummary) =>
		orderAction(async () => {
			const forId = id;
			await linkOrder(forId, o.id);
			if (forId === id) searchOpen = false;
		});

	const focusOnMount = (node: HTMLElement) => node.focus();
</script>

{#if tx && orderSection}
	<section class="orders">
		<h3>{t(orderSectionTitleKey(links))}</h3>
		{#each links as l (l.link_id)}
			{@const o = l.order}
			<article class="order" class:suggested={l.status === 'suggested'}>
				<div class="o-head">
					<Package size={16} />
					<div class="o-id">
						{#if o.counterparty}
							<strong class="truncate" title={o.counterparty}>{o.counterparty}</strong>
							<span class="faint-inline truncate">
								{o.merchant_name} · <span class="mono" title={t('orders.paypalCode')}>{o.order_number}</span>
							</span>
						{:else}
							<strong class="truncate" title={o.merchant_name}>{o.merchant_name}</strong>
							<span class="mono faint-inline">{o.order_number}</span>
						{/if}
					</div>
					{#if l.status === 'suggested'}
						<span class="badge sug-badge" title={t('orders.suggestionHint')}>{t('orders.suggestion')}</span>
					{/if}
				</div>
				<div class="o-meta">
					<span>{day(o.order_date)}</span>
					<span class="amount">{money(o.total, o.currency)}</span>
					{#if o.status}<span class="chip">{o.status}</span>{/if}
					{#if o.payment_method}<span class="chip">{o.payment_method}</span>{/if}
					{#if o.refunded && Number(o.refunded) !== 0}
						<span class="chip refund">{t('orders.refunded', { amount: money(o.refunded, o.currency) })}</span>
					{/if}
				</div>
				{#if l.status === 'suggested'}
					<p class="hint o-hint">{t('orders.suggestionHint')}</p>
				{:else if l.method !== 'amount'}
					<p class="hint o-hint">
						{l.method === 'manual' ? t('orders.methodManual') : t(MERCHANT_KIND_INFO[o.merchant_kind].referenceHintKey)}
					</p>
				{/if}
				{#if o.items.length}
					<ul class="items">
						{#each o.items as item, i (i)}
							<li>
								<span class="qty">{item.quantity > 1 ? `${item.quantity}×` : ''}</span>
								<span class="iname clamp-2" title={item.name}>{item.name}</span>
								<span class="iamt amount">{item.amount !== null ? money(item.amount, o.currency) : ''}</span>
							</li>
						{/each}
					</ul>
				{:else if MERCHANT_KIND_INFO[o.merchant_kind].listsItems}
					<p class="hint o-hint">{t('orders.noItems')}</p>
				{/if}
				<div class="o-actions">
					{#if l.status === 'suggested'}
						<button type="button" class="confirm" onclick={() => confirmLink(l)}>
							<Check size={15} />
							{t('orders.matches')}
						</button>
						<button type="button" class="reject" onclick={() => dropLink(l)}>
							<X size={15} />
							{t('orders.matchesNot')}
						</button>
					{:else}
						<button type="button" class="reject" onclick={() => dropLink(l)}>
							<X size={15} />
							{t('orders.remove')}
						</button>
					{/if}
				</div>
			</article>
		{/each}
		{#if merchantIds.length}
			<button type="button" class="secondary wide assign" bind:this={searchAnchor} aria-expanded={searchOpen} onclick={toggleSearch}>
				<Search size={16} />
				{t('orders.assign')}
			</button>
			<Popover bind:open={searchOpen} anchor={searchAnchor} label={t('orders.searchLabel')} minWidth={300}>
				<div class="o-search">
					<input
						type="text"
						bind:value={query}
						oninput={onQuery}
						use:focusOnMount
						placeholder={t('orders.searchPlaceholder')}
						aria-label={t('orders.searchLabel')}
						autocomplete="off"
						spellcheck="false"
					/>
					{#if !query.trim()}<p class="hint">{t('orders.sameAmount')}</p>{/if}
					<div class="o-results" aria-busy={searching}>
						{#each found as o (o.id)}
							<button type="button" class="o-res" onclick={() => pickOrder(o)}>
								<span class="r-top">
									{#if o.counterparty}
										<span class="r-name truncate">{o.counterparty}</span>
									{:else}
										<span class="mono">{o.order_number}</span>
									{/if}
									<span class="amount">{money(o.total, o.currency)}</span>
								</span>
								<span class="r-sub clamp-2">{o.first_item ?? ''}</span>
								<span class="r-sub">
									{day(o.order_date)}{#if o.linked}
										· {t('orders.alreadyLinked')}{/if}
								</span>
							</button>
						{:else}
							<p class="hint">{searching ? t('orders.searching') : t('orders.searchEmpty')}</p>
						{/each}
					</div>
				</div>
			</Popover>
		{/if}
	</section>
{/if}

<style>
	section {
		padding: 1rem 0;
	}
	h3 {
		margin: 0 0 0.65rem;
		font-size: 0.72rem;
		font-weight: 650;
		text-transform: uppercase;
		letter-spacing: 0.06em;
		color: var(--faint);
	}
	.chip {
		padding: 0.2rem 0.6rem;
		border-radius: 999px;
		background: var(--surface-2);
		color: var(--muted);
		font-size: 0.78rem;
		font-weight: 600;
	}
	.confirm {
		flex: none;
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		padding: 0.35rem 0.75rem;
		border-radius: 999px;
		background: var(--accent-soft);
		color: var(--accent-strong);
		box-shadow: none;
		font-size: 0.82rem;
	}
	.confirm:hover {
		background: var(--accent);
		color: #fff;
		filter: none;
	}
	.hint {
		margin: 0.6rem 0 0;
		font-size: 0.8rem;
		color: var(--muted);
	}
	.mono {
		font-family: ui-monospace, 'SF Mono', 'Cascadia Mono', Menlo, Consolas, monospace;
		font-size: 0.84rem;
		letter-spacing: 0.01em;
	}
	.wide {
		width: 100%;
		display: inline-flex;
		justify-content: center;
		gap: 0.4rem;
	}
	.orders .order {
		display: grid;
		gap: 0.5rem;
		padding: 0.75rem;
		margin-bottom: 0.6rem;
		border: 1px solid var(--border);
		border-radius: var(--radius-sm);
		background: var(--surface);
		min-width: 0;
	}
	.orders .order.suggested {
		border-style: dashed;
		border-color: var(--warn);
		background: var(--warn-soft);
	}
	.o-head {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		color: var(--accent-strong);
	}
	.o-head > :global(svg) {
		flex: none;
	}
	.o-id {
		flex: 1;
		min-width: 0;
		display: grid;
		color: var(--text);
	}
	.faint-inline {
		color: var(--muted);
		font-size: 0.8rem;
	}
	.sug-badge {
		flex: none;
		background: var(--surface);
		color: var(--warn);
	}
	.o-meta {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.3rem 0.5rem;
		font-size: 0.85rem;
		color: var(--muted);
	}
	.o-meta .amount {
		color: var(--text);
		font-weight: 650;
	}
	.chip.refund {
		background: var(--accent-soft);
		color: var(--accent-strong);
	}
	.o-meta .chip {
		max-width: 100%;
		overflow-wrap: anywhere;
	}
	.o-hint {
		margin: 0;
	}
	.items {
		list-style: none;
		margin: 0;
		padding: 0.4rem 0 0;
		border-top: 1px solid var(--border);
		display: grid;
		gap: 0.4rem;
		font-size: 0.85rem;
	}
	.items li {
		display: grid;
		grid-template-columns: auto minmax(0, 1fr) auto;
		gap: 0.5rem;
		align-items: baseline;
	}
	.items .qty:empty {
		display: none;
	}
	.items li:has(.qty:empty) {
		grid-template-columns: minmax(0, 1fr) auto;
	}
	.items .qty {
		color: var(--muted);
		font-variant-numeric: tabular-nums;
	}
	.items .iamt {
		white-space: nowrap;
		color: var(--muted);
	}
	.o-actions {
		display: flex;
		flex-wrap: wrap;
		gap: 0.4rem;
	}
	.o-actions button {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		padding: 0.35rem 0.75rem;
		border-radius: 999px;
		font-size: 0.82rem;
		box-shadow: none;
	}
	.o-actions .reject {
		background: var(--surface-2);
		color: var(--muted);
	}
	.o-actions .reject:hover {
		background: var(--surface-3);
		filter: none;
	}
	.assign {
		margin-top: 0.2rem;
	}
	.o-search {
		display: grid;
		gap: 0.5rem;
		padding: 0.6rem;
	}
	.o-search input {
		width: 100%;
	}
	.o-search .hint {
		margin: 0;
	}
	.o-results {
		display: grid;
		gap: 0.2rem;
		max-height: 18rem;
		overflow-y: auto;
	}
	.o-res {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		justify-content: stretch;
		align-items: start;
		gap: 0.1rem;
		width: 100%;
		padding: 0.45rem 0.6rem;
		border-radius: var(--radius-sm);
		background: transparent;
		color: var(--text);
		box-shadow: none;
		text-align: left;
		font-weight: 400;
		min-width: 0;
	}
	.o-res:hover {
		box-shadow: none;
		background: var(--surface-2);
		filter: none;
	}
	.r-top {
		display: flex;
		justify-content: space-between;
		gap: 0.5rem;
		font-size: 0.85rem;
	}
	.r-top .amount {
		flex: none;
		font-weight: 650;
	}
	.r-name {
		min-width: 0;
		font-weight: 600;
	}
	.r-sub {
		font-size: 0.78rem;
		color: var(--muted);
		overflow-wrap: anywhere;
	}
	@media (max-width: 760px) {
		.mono {
			font-size: 0.8rem;
		}
	}
</style>
