<!--
	Review list under the merchant import: assign orders and payments to bank transactions in one place.
	Suggestions (amount and date fit) are confirmed or rejected, orders without a booking get a
	candidate list or a search for the booking. Everything uses the existing link endpoints.
-->
<script lang="ts">
	import {
		confirmMerchantSuggestions,
		confirmOrderLink,
		getMerchantReview,
		linkOrder,
		removeOrderLink,
		searchOrderTransactions
	} from './api';
	import {
		briefName,
		itemsPreview,
		orderTitle,
		previewOpenOrders,
		reviewIsEmpty,
		unambiguousCount,
		withLinkedOrder,
		withoutSuggestions
	} from './merchants';
	import { day, money } from './format';
	import { t } from './i18n/index.svelte';
	import { Popover } from './ui';
	import type { MerchantKind, MerchantOrder, MerchantReview, ReviewSuggestion, TransactionBrief } from './types';
	import Check from '@lucide/svelte/icons/check';
	import CircleAlert from '@lucide/svelte/icons/circle-alert';
	import CircleCheck from '@lucide/svelte/icons/circle-check';
	import ChevronDown from '@lucide/svelte/icons/chevron-down';
	import ChevronUp from '@lucide/svelte/icons/chevron-up';
	import Landmark from '@lucide/svelte/icons/landmark';
	import Package from '@lucide/svelte/icons/package';
	import Search from '@lucide/svelte/icons/search';
	import TriangleAlert from '@lucide/svelte/icons/triangle-alert';
	import X from '@lucide/svelte/icons/x';

	let {
		merchantId,
		kind,
		version = 0,
		onchange
	}: {
		merchantId: number;
		kind: MerchantKind;
		/** Bump to load the review again (after an upload) */
		version?: number;
		/** Called after every change, so the merchant counts can be reloaded */
		onchange?: () => void;
	} = $props();

	let review = $state<MerchantReview | null>(null);
	let loading = $state(true);
	let error = $state('');
	let busy = $state(false);
	let expanded = $state(false);
	let seq = 0;

	let visibleOrders = $derived(review ? previewOpenOrders(review.open_orders, expanded) : []);
	let sure = $derived(review ? unambiguousCount(review) : 0);
	let hiddenCount = $derived(review ? review.open_orders.length - visibleOrders.length : 0);
	const k = (key: 'order' | 'suggestionsHint' | 'openHint' | 'done') => t(`review.${kind}.${key}`);

	async function load(quiet = false) {
		const mine = ++seq;
		if (!quiet) loading = true;
		try {
			const res = await getMerchantReview(merchantId);
			if (mine === seq) {
				review = res;
				error = '';
			}
		} catch (e) {
			if (mine === seq) error = (e as Error).message;
		} finally {
			if (mine === seq) loading = false;
		}
	}

	$effect(() => {
		void merchantId;
		void version;
		expanded = false;
		load();
	});

	/** Runs an action with the buttons disabled; failures are shown above the list. */
	async function act(fn: () => Promise<void>) {
		if (busy) return;
		busy = true;
		try {
			await fn();
			error = '';
			onchange?.();
		} catch (e) {
			error = (e as Error).message;
		} finally {
			busy = false;
		}
	}

	// A conflicting suggestion has competitors whose state changes with it: the server knows
	const confirmOne = (s: ReviewSuggestion) =>
		act(async () => {
			await confirmOrderLink(s.link_id);
			if (review && !s.conflict) review = withoutSuggestions(review, [s.link_id]);
			else await load(true);
		});

	// Rejecting can turn the order into an open one with new candidates: the server knows
	const rejectOne = (linkId: number) =>
		act(async () => {
			await removeOrderLink(linkId);
			await load(true);
		});

	const confirmAll = () =>
		act(async () => {
			await confirmMerchantSuggestions(merchantId);
			await load(true); // conflicting suggestions stay
		});

	const assign = (order: MerchantOrder, tx: TransactionBrief) =>
		act(async () => {
			await linkOrder(tx.id, order.id);
			searchOpen = false;
			if (review) review = withLinkedOrder(review, order.id, tx.id);
		});

	// --- Search for the booking of an order ---------------------------------------
	let searchOpen = $state(false);
	let searchAnchor = $state<HTMLElement>();
	let searchOrder = $state<MerchantOrder>();
	let query = $state('');
	let found = $state<TransactionBrief[]>([]);
	let searching = $state(false);
	let searchTimer: ReturnType<typeof setTimeout> | undefined;
	let searchSeq = 0;

	async function runSearch() {
		if (!searchOrder) return;
		const mine = ++searchSeq;
		searching = true;
		try {
			const res = await searchOrderTransactions(merchantId, searchOrder.id, { q: query.trim() || undefined, limit: 20 });
			if (mine === searchSeq) found = res;
		} catch (e) {
			if (mine === searchSeq) error = (e as Error).message;
		} finally {
			if (mine === searchSeq) searching = false;
		}
	}

	function openSearch(e: MouseEvent, order: MerchantOrder) {
		const button = e.currentTarget as HTMLElement;
		if (searchOpen && searchAnchor === button) {
			searchOpen = false;
			return;
		}
		searchAnchor = button;
		searchOrder = order;
		query = '';
		found = [];
		searchOpen = true;
		runSearch();
	}

	function onQuery() {
		clearTimeout(searchTimer);
		searchTimer = setTimeout(runSearch, 250);
	}

	const focusOnMount = (node: HTMLElement) => node.focus();
</script>

{#snippet bankBlock(tx: TransactionBrief)}
	<div class="side">
		<div class="head">
			<Landmark size={16} />
			<div class="id">
				<strong class="truncate" title={briefName(tx)}>{briefName(tx)}</strong>
				<span class="faint truncate">{day(tx.booking_date)} · {tx.account_name}</span>
			</div>
			<span class="amount strong">{money(tx.amount, tx.currency)}</span>
		</div>
		{#if tx.purpose}<p class="purpose clamp-2" title={tx.purpose}>{tx.purpose}</p>{/if}
	</div>
{/snippet}

{#snippet orderBlock(o: MerchantOrder)}
	{@const preview = itemsPreview(o.items)}
	<div class="side">
		<div class="head">
			<Package size={16} />
			<div class="id">
				<strong class="truncate" title={orderTitle(o)}>{orderTitle(o)}</strong>
				<span class="faint truncate">
					<span class="mono" title={o.counterparty ? t('orders.paypalCode') : ''}>{o.order_number}</span> · {day(o.order_date)}
				</span>
			</div>
			<span class="amount strong">{money(o.total, o.currency)}</span>
		</div>
		{#if preview.shown.length}
			<ul class="items">
				{#each preview.shown as item, i (i)}
					<li>
						<span class="iname clamp-2" title={item.name}>{item.quantity > 1 ? `${item.quantity}× ` : ''}{item.name}</span>
					</li>
				{/each}
				{#if preview.more > 0}
					<li class="faint">{t('review.moreItems', { count: preview.more })}</li>
				{/if}
			</ul>
		{/if}
	</div>
{/snippet}

<div class="review">
	<div class="top">
		<h3>{t('review.title')}</h3>
		{#if review && !reviewIsEmpty(review)}
			<span class="badges">
				{#if review.suggestions_count}
					<span class="badge warn-badge">{t('review.summary.suggestions', { count: review.suggestions_count })}</span>
				{/if}
				{#if review.open_orders_count}
					<span class="badge">{t('review.summary.open', { count: review.open_orders_count })}</span>
				{/if}
			</span>
		{/if}
	</div>

	{#if error}
		<div class="error"><CircleAlert size={18} /> <span class="break-anywhere">{error}</span></div>
	{/if}

	{#if loading && !review}
		<p class="muted small">{t('review.loading')}</p>
	{:else if review}
		{#if reviewIsEmpty(review)}
			<div class="ok"><CircleCheck size={18} /> <span>{k('done')}</span></div>
		{/if}

		{#if review.suggestions.length}
			<section>
				<div class="sec-head">
					<h4>{t('review.suggestionsTitle')}</h4>
					{#if sure > 0}
						<button type="button" class="all" disabled={busy} onclick={confirmAll}>
							<Check size={16} />
							{t(sure === review.suggestions.length ? 'review.confirmAll' : 'review.confirmSure', { count: sure })}
						</button>
					{/if}
				</div>
				<p class="hint">{k('suggestionsHint')}</p>
				{#each review.suggestions as s (s.link_id)}
					<article class="pair suggested">
						{#if s.conflict}
							<p class="conflict"><TriangleAlert size={15} /> <span>{t('review.conflict')}</span></p>
						{/if}
						<div class="sides">
							{@render bankBlock(s.transaction)}
							{@render orderBlock(s.order)}
						</div>
						<div class="actions">
							<button type="button" class="confirm" disabled={busy} onclick={() => confirmOne(s)}>
								<Check size={15} />
								{t('orders.matches')}
							</button>
							<button type="button" class="reject" disabled={busy} onclick={() => rejectOne(s.link_id)}>
								<X size={15} />
								{t('orders.matchesNot')}
							</button>
						</div>
					</article>
				{/each}
			</section>
		{/if}

		{#if review.open_orders.length}
			<section>
				<div class="sec-head">
					<h4>{t('review.openTitle')}</h4>
				</div>
				<p class="hint">{k('openHint')}</p>
				{#each visibleOrders as o (o.order.id)}
					<article class="pair">
						{@render orderBlock(o.order)}
						{#if o.candidates.length}
							<p class="cand-title">{t('review.candidates', { count: o.candidates.length })}</p>
							<ul class="cands">
								{#each o.candidates as c (c.id)}
									<li>
										<div class="side">
											<div class="head">
												<Landmark size={16} />
												<div class="id">
													<strong class="truncate" title={briefName(c)}>{briefName(c)}</strong>
													<span class="faint truncate">{day(c.booking_date)} · {c.account_name}</span>
												</div>
												<span class="amount strong">{money(c.amount, c.currency)}</span>
											</div>
											{#if c.purpose}<p class="purpose clamp-2" title={c.purpose}>{c.purpose}</p>{/if}
										</div>
										<button type="button" class="confirm" disabled={busy} onclick={() => assign(o.order, c)}>
											<Check size={15} />
											{t('review.assign')}
										</button>
									</li>
								{/each}
							</ul>
						{/if}
						<div class="actions">
							<button type="button" class="secondary find" onclick={(e) => openSearch(e, o.order)}>
								<Search size={15} />
								{o.candidates.length ? t('review.searchOther') : t('review.search')}
							</button>
						</div>
					</article>
				{/each}
				{#if hiddenCount > 0 || expanded}
					<button type="button" class="secondary more" onclick={() => (expanded = !expanded)}>
						{#if expanded}
							<ChevronUp size={16} />
							{t('review.showLess')}
						{:else}
							<ChevronDown size={16} />
							{t('review.showAll', { count: review.open_orders.length })}
						{/if}
					</button>
				{/if}
				{#if review.open_orders_count > review.open_orders.length}
					<p class="hint">{t('review.capped', { shown: review.open_orders.length, total: review.open_orders_count })}</p>
				{/if}
			</section>
		{/if}
	{/if}
</div>

<Popover bind:open={searchOpen} anchor={searchAnchor} label={t('review.searchLabel')} minWidth={320}>
	<div class="search">
		<input
			type="text"
			bind:value={query}
			oninput={onQuery}
			use:focusOnMount
			placeholder={t('review.searchPlaceholder')}
			aria-label={t('review.searchLabel')}
			autocomplete="off"
			spellcheck="false"
		/>
		{#if !query.trim()}<p class="hint">{t('review.sameAmount')}</p>{/if}
		<div class="results" aria-busy={searching}>
			{#each found as c (c.id)}
				<button type="button" class="res" disabled={busy} onclick={() => searchOrder && assign(searchOrder, c)}>
					<span class="r-top">
						<span class="r-name truncate">{briefName(c)}</span>
						<span class="amount">{money(c.amount, c.currency)}</span>
					</span>
					<span class="r-sub">{day(c.booking_date)} · {c.account_name}</span>
					{#if c.purpose}<span class="r-sub clamp-2">{c.purpose}</span>{/if}
				</button>
			{:else}
				<p class="hint">{searching ? t('review.searching') : t('review.searchEmpty')}</p>
			{/each}
		</div>
	</div>
</Popover>

<style>
	.review {
		min-width: 0;
		margin-top: 1.25rem;
	}
	.top {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.4rem 0.75rem;
		margin-bottom: 0.75rem;
	}
	h3 {
		margin: 0;
		font-size: 1rem;
		font-weight: 650;
	}
	.badges {
		display: flex;
		flex-wrap: wrap;
		gap: 0.4rem;
	}
	.warn-badge {
		background: var(--warn-soft);
		color: var(--warn);
	}
	section {
		margin-bottom: 1.25rem;
		min-width: 0;
	}
	.sec-head {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 0.5rem 1rem;
		margin-bottom: 0.2rem;
	}
	h4 {
		margin: 0;
		font-size: 0.78rem;
		font-weight: 650;
		text-transform: uppercase;
		letter-spacing: 0.06em;
		color: var(--muted);
	}
	.hint {
		margin: 0 0 0.7rem;
		font-size: 0.85rem;
		color: var(--muted);
	}
	.all {
		padding: 0.45rem 0.95rem;
		font-size: 0.85rem;
	}
	.pair {
		display: grid;
		gap: 0.6rem;
		min-width: 0;
		padding: 0.75rem;
		margin-bottom: 0.6rem;
		border: 1px solid var(--border);
		border-radius: var(--radius);
		background: var(--surface);
		box-shadow: var(--shadow);
	}
	.pair.suggested {
		border-style: dashed;
		border-color: var(--warn);
		background: var(--warn-soft);
		box-shadow: none;
	}
	.conflict {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		margin: 0;
		font-size: 0.82rem;
		font-weight: 600;
		color: var(--warn);
	}
	.conflict > :global(svg) {
		flex: none;
	}
	.sides {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: 0.5rem;
		min-width: 0;
	}
	.side {
		display: grid;
		gap: 0.35rem;
		min-width: 0;
		padding: 0.6rem 0.7rem;
		border-radius: var(--radius-sm);
		background: var(--surface);
		align-content: start;
	}
	.pair:not(.suggested) > .side {
		background: transparent;
		padding: 0;
	}
	.head {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		min-width: 0;
		color: var(--accent-strong);
	}
	.head > :global(svg) {
		flex: none;
	}
	.id {
		flex: 1;
		min-width: 0;
		display: grid;
		color: var(--text);
	}
	.faint {
		font-size: 0.8rem;
		color: var(--muted);
	}
	.strong {
		flex: none;
		font-weight: 650;
		color: var(--text);
		font-size: 0.92rem;
	}
	.purpose {
		margin: 0;
		font-size: 0.82rem;
		color: var(--muted);
	}
	.items {
		list-style: none;
		margin: 0;
		padding: 0.4rem 0 0;
		border-top: 1px solid var(--border);
		display: grid;
		gap: 0.25rem;
		font-size: 0.85rem;
	}
	.items li {
		min-width: 0;
	}
	.cand-title {
		margin: 0.1rem 0 0;
		font-size: 0.78rem;
		font-weight: 600;
		color: var(--muted);
	}
	.cands {
		list-style: none;
		margin: 0;
		padding: 0;
		display: grid;
		gap: 0.4rem;
	}
	.cands li {
		display: grid;
		grid-template-columns: minmax(0, 1fr) auto;
		align-items: center;
		gap: 0.5rem 0.75rem;
		min-width: 0;
		padding: 0.55rem 0.7rem;
		border: 1px dashed var(--warn);
		border-radius: var(--radius-sm);
		background: var(--warn-soft);
	}
	.cands .side {
		background: transparent;
		padding: 0;
	}
	.actions {
		display: flex;
		flex-wrap: wrap;
		gap: 0.4rem;
	}
	.actions button,
	.cands button,
	.more {
		padding: 0.4rem 0.85rem;
		font-size: 0.82rem;
		box-shadow: none;
	}
	.actions .reject {
		background: var(--surface);
		color: var(--muted);
	}
	.actions .reject:hover {
		background: var(--surface-3);
		filter: none;
	}
	.more {
		width: 100%;
		margin-bottom: 0.5rem;
	}
	.search {
		display: grid;
		gap: 0.5rem;
		padding: 0.6rem;
	}
	.search input {
		width: 100%;
	}
	.search .hint {
		margin: 0;
	}
	.results {
		display: grid;
		gap: 0.2rem;
		max-height: 18rem;
		overflow-y: auto;
	}
	.res {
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
	.res:hover {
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

	@media (max-width: 420px) {
		.cands li {
			grid-template-columns: minmax(0, 1fr);
		}
		.cands button,
		.actions button {
			flex: 1 1 auto;
		}
	}
</style>
