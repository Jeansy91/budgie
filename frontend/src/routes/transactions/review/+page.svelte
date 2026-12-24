<!--
	"Zu prüfen": everything that waits for a decision, in three sections that do not overlap.
	Each section shows the first few entries; handled rows disappear and the counts follow.
-->
<script lang="ts">
	import { page } from '$app/state';
	import { pushState } from '$app/navigation';
	import { api, confirmOrderLink, getMerchantReview, listMerchants, removeOrderLink } from '#lib/api.ts';
	import CategorySelect from '#lib/categories/CategorySelect.svelte';
	import SplitChip from '#lib/transactions/SplitChip.svelte';
	import TransactionDetail from '#lib/transactions/TransactionDetail.svelte';
	import TransactionTabs from '#lib/transactions/TransactionTabs.svelte';
	import { loadNavCounts } from '#lib/navCounts.svelte.ts';
	import { UNCATEGORIZED_FILTER, UNSURE_FILTER } from '#lib/transactions/reviewCounts.ts';
	import { categoryColors } from '#lib/colors.ts';
	import { briefName, itemsPreview, orderTitle, txName } from '#lib/merchants/merchants.ts';
	import { categoryLabels, day, money } from '#lib/format.ts';
	import { getLocale, t } from '#lib/i18n/index.svelte.ts';
	import type { Account, Category, MerchantAccount, MerchantOrder, ReviewSuggestion, Transaction } from '#lib/types.ts';
	import Check from '@lucide/svelte/icons/check';
	import CircleAlert from '@lucide/svelte/icons/circle-alert';
	import CircleCheck from '@lucide/svelte/icons/circle-check';
	import X from '@lucide/svelte/icons/x';

	/** Entries per section at first, and how many "show more" adds */
	const PREVIEW = 5;
	const STEP = 100;
	/** Largest page the API delivers */
	const MAX = 1000;

	interface Section {
		filter: Record<string, boolean>;
		items: Transaction[];
		total: number;
		limit: number;
	}
	interface Suggestion extends ReviewSuggestion {
		merchant: MerchantAccount;
	}

	let unsure = $state<Section>({ filter: UNSURE_FILTER, items: [], total: 0, limit: PREVIEW });
	let open = $state<Section>({ filter: UNCATEGORIZED_FILTER, items: [], total: 0, limit: PREVIEW });
	let suggestions = $state<Suggestion[]>([]);
	let orderLimit = $state(PREVIEW);
	let categories = $state<Category[]>([]);
	let accounts = $state<Account[]>([]);
	let loaded = $state(false);
	let loadError = $state('');
	/** Running actions and failed ones, per row ("t12" = transaction, "l7" = order link) */
	let busy = $state<Record<string, boolean>>({});
	let rowErrors = $state<Record<string, string>>({});

	let labels = $derived(categoryLabels(categories));
	let catColor = $derived(categoryColors(categories));
	let accountNames = $derived(new Map(accounts.map((a) => [a.id, a.name])));
	let merchantsWithSuggestions = $derived([...new Map(suggestions.map((s) => [s.merchant.id, s.merchant])).values()]);
	let done = $derived(unsure.total === 0 && open.total === 0 && suggestions.length === 0);

	// Only the answer to the newest request of each list counts
	const latest = { unsure: 0, open: 0, orders: 0 };

	async function loadSection(section: Section, key: 'unsure' | 'open') {
		const mine = ++latest[key];
		const res = await api<{ items: Transaction[]; total: number }>('/transactions', {
			params: { ...section.filter, limit: Math.min(section.limit, MAX) }
		});
		if (mine !== latest[key]) return;
		section.items = res.items;
		section.total = res.total;
	}

	async function loadOrders() {
		const mine = ++latest.orders;
		const merchants = (await listMerchants()).filter((m) => m.suggested_count > 0);
		const reviews = await Promise.all(
			merchants.map(async (merchant) => (await getMerchantReview(merchant.id)).suggestions.map((s) => ({ ...s, merchant })))
		);
		if (mine !== latest.orders) return;
		suggestions = reviews.flat().sort((a, b) => b.transaction.booking_date.localeCompare(a.transaction.booking_date));
	}

	async function run(...loads: Promise<unknown>[]) {
		try {
			await Promise.all(loads);
			loadError = '';
		} catch (e) {
			loadError = (e as Error).message;
		}
	}
	const loadTransactions = () => run(loadSection(unsure, 'unsure'), loadSection(open, 'open'));
	const loadAll = () => run(loadSection(unsure, 'unsure'), loadSection(open, 'open'), loadOrders());
	function refresh() {
		loadNavCounts();
		return loadAll();
	}

	run(
		api<Category[]>('/categories').then((c) => (categories = c)),
		api<Account[]>('/accounts').then((a) => (accounts = a))
	);
	loadAll().then(() => (loaded = true));

	function more(section: Section, key: 'unsure' | 'open') {
		section.limit = section.items.length + STEP;
		run(loadSection(section, key));
	}

	/** Runs the action of a row; on failure the row stays and shows the message. */
	async function act(key: string, fn: () => Promise<unknown>) {
		if (busy[key]) return false;
		busy[key] = true;
		delete rowErrors[key];
		try {
			await fn();
			return true;
		} catch (e) {
			rowErrors[key] = (e as Error).message;
			return false;
		} finally {
			delete busy[key];
		}
	}

	function drop(section: Section, id: number) {
		if (!section.items.some((x) => x.id === id)) return;
		section.items = section.items.filter((x) => x.id !== id);
		section.total -= 1;
	}

	async function setCategory(tx: Transaction, category_id: number | null) {
		// "No category" on a booking that has none changes nothing
		if (category_id === null && tx.category_id === null && tx.suggested_category_id === null) return;
		if (!(await act(`t${tx.id}`, () => api(`/transactions/${tx.id}`, { method: 'PATCH', body: { category_id } })))) return;
		drop(unsure, tx.id);
		drop(open, tx.id);
		loadNavCounts();
		loadTransactions();
	}

	/** Confirming or rejecting a suggested order can move its booking into another section. */
	async function answer(s: Suggestion, fn: (linkId: number) => Promise<unknown>) {
		if (!(await act(`l${s.link_id}`, () => fn(s.link_id)))) return;
		suggestions = suggestions.filter((x) => x.link_id !== s.link_id);
		refresh();
	}

	function orderPreview(order: MerchantOrder): string {
		const { shown, more } = itemsPreview(order.items, 1);
		if (!shown.length) return orderTitle(order);
		const [item] = shown;
		return `${item.quantity > 1 ? `${item.quantity}× ` : ''}${item.name}${more ? ` +${more}` : ''}`;
	}

	// Detail panel, as in the list: opening adds a history entry, so the back button closes it
	let detailId = $derived(page.state.tx ?? null);
	function openDetail(id: number) {
		if (detailId === null) pushState('', { tx: id });
	}

	const list = (names: string[]) => new Intl.ListFormat(getLocale(), { type: 'conjunction' }).format(names);
</script>

<svelte:head><title>{t('reviewPage.tabReview')} · Budgie</title></svelte:head>

<div class="page-head">
	<div>
		<h1>{t('nav.transactions')}</h1>
		<p>{t('reviewPage.subtitle')}</p>
	</div>
</div>

<TransactionTabs />

{#if loadError}
	<div class="error" role="alert"><CircleAlert size={18} /> <span class="break-anywhere">{loadError}</span></div>
{/if}

{#snippet head(title: string, sub: string)}
	<div class="sec-head">
		<h2>{title}</h2>
		<p class="break-anywhere">{sub}</p>
	</div>
{/snippet}

{#snippet text(id: number, name: string, sub: string, amount: string)}
	<button
		type="button"
		class="open"
		aria-label={t('transactions.rowLabel', { payee: name, amount: money(amount) })}
		onclick={() => openDetail(id)}
	>
		<span class="name truncate" title={name}>{name}</span>
		<span class="sub truncate">{sub}</span>
	</button>
{/snippet}

{#snippet sum(amount: string, currency: string)}
	<span class="amount sum" class:pos={Number(amount) > 0}>{money(amount, currency)}</span>
{/snippet}

{#snippet rowError(key: string)}
	{#if rowErrors[key]}
		<p class="row-error break-anywhere" role="alert">{rowErrors[key]}</p>
	{/if}
{/snippet}

{#snippet moreButton(count: number, onclick: () => void)}
	{#if count > 0}
		<div class="foot"><button type="button" class="link" {onclick}>{t('reviewPage.more', { count })}</button></div>
	{/if}
{/snippet}

{#snippet txSection(section: Section, key: 'unsure' | 'open', title: string)}
	{#if section.total > 0}
		<section>
			{@render head(title, t('transactions.count', { count: section.total }))}
			<div class="card rows">
				<ul>
					{#each section.items as tx (tx.id)}
						{@const guess = tx.category_id ?? tx.suggested_category_id}
						{@const rowKey = `t${tx.id}`}
						<li class="item" class:plain={key === 'open'}>
							{@render text(
								tx.id,
								txName(tx),
								[day(tx.booking_date), accountNames.get(tx.account_id)].filter(Boolean).join(', '),
								tx.amount
							)}
							{#if key === 'unsure' && guess !== null}
								<span class="guess">
									<span class="tag truncate" title={labels.get(guess)}>{labels.get(guess)?.split(' › ').pop()}?</span>
								</span>
							{/if}
							{@render sum(tx.amount, tx.currency)}
							<div class="actions">
								{#if key === 'unsure'}
									<button type="button" class="secondary" disabled={busy[rowKey]} onclick={() => setCategory(tx, guess)}>
										<Check size={16} />
										{t('orders.matches')}
									</button>
									<div class="change">
										<CategorySelect {categories} value={guess} triggerText={t('reviewPage.change')} onchange={(v) => setCategory(tx, v)} />
									</div>
								{:else if tx.category_source === 'split'}
									<!-- Only a share lacks its category: a choice here would replace the whole split -->
									<SplitChip splits={tx.splits} {labels} colors={catColor} onclick={() => openDetail(tx.id)} />
								{:else}
									<div class="choose">
										<CategorySelect
											{categories}
											value={null}
											triggerText={t('categorySelect.choose')}
											onchange={(v) => setCategory(tx, v)}
										/>
									</div>
								{/if}
							</div>
							{@render rowError(rowKey)}
						</li>
					{/each}
				</ul>
				{@render moreButton(section.total - section.items.length, () => more(section, key))}
			</div>
		</section>
	{/if}
{/snippet}

{#if !loaded}
	<p class="muted">{t('reviewPage.loading')}</p>
{:else}
	{@render txSection(unsure, 'unsure', t('reviewPage.unsureTitle'))}

	{#if suggestions.length > 0}
		<section>
			{@render head(
				t('reviewPage.ordersTitle'),
				t('reviewPage.ordersCount', { count: suggestions.length, names: list(merchantsWithSuggestions.map((m) => m.name)) })
			)}
			<div class="card rows">
				<ul>
					{#each suggestions.slice(0, orderLimit) as s (s.link_id)}
						{@const rowKey = `l${s.link_id}`}
						{@const preview = orderPreview(s.order)}
						<li class="item order">
							{@render text(
								s.transaction.id,
								briefName(s.transaction),
								`${day(s.transaction.booking_date)}, ${s.transaction.account_name}`,
								s.transaction.amount
							)}
							<span class="guess">
								<span class="tag truncate" title={preview}>{preview}?</span>
								{#if s.conflict}<span class="conflict">{t('reviewPage.conflict')}</span>{/if}
							</span>
							{@render sum(s.transaction.amount, s.transaction.currency)}
							<div class="actions">
								<button type="button" class="secondary" disabled={busy[rowKey]} onclick={() => answer(s, confirmOrderLink)}>
									<Check size={16} />
									{t('orders.matches')}
								</button>
								<button type="button" class="ghost reject" disabled={busy[rowKey]} onclick={() => answer(s, removeOrderLink)}>
									<X size={16} />
									{t('orders.matchesNot')}
								</button>
							</div>
							{@render rowError(rowKey)}
						</li>
					{/each}
				</ul>
				{@render moreButton(suggestions.length - orderLimit, () => (orderLimit += STEP))}
				<div class="foot merchants">
					{#each merchantsWithSuggestions as m (m.id)}
						<a class="break-anywhere" href={`/transactions/review/${m.id}`}>{t('reviewPage.merchantPage', { name: m.name })}</a>
					{/each}
				</div>
			</div>
		</section>
	{/if}

	{@render txSection(open, 'open', t('reviewPage.openTitle'))}

	{#if done && !loadError}
		<div class="card done">
			<CircleCheck size={40} />
			<h2>{t('reviewPage.doneTitle')}</h2>
			<p class="muted">{t('reviewPage.doneText')}</p>
			<a href="/transactions?month=all">{t('reviewPage.toAll')}</a>
		</div>
	{/if}
{/if}

{#if detailId !== null}
	<TransactionDetail id={detailId} {categories} {accounts} onclose={() => history.back()} onchange={refresh} onreload={refresh} />
{/if}

<style>
	section {
		margin-bottom: 2rem;
		min-width: 0;
	}
	.sec-head {
		margin-bottom: 0.75rem;
	}
	.sec-head h2 {
		margin: 0;
		font-size: 1.1rem;
	}
	.sec-head p {
		margin: 0.1rem 0 0;
		color: var(--muted);
		font-size: 0.92rem;
	}
	.rows {
		padding: 0;
		margin: 0;
	}
	ul {
		list-style: none;
		margin: 0;
		padding: 0;
	}
	.item {
		display: grid;
		grid-template-columns: minmax(0, 1fr) minmax(0, 14rem) 7.5rem auto;
		grid-template-areas: 'text guess sum actions';
		align-items: center;
		gap: 0.35rem 1rem;
		padding: 0.65rem 1.25rem;
	}
	.item + .item {
		border-top: 1px solid var(--border);
	}
	.item.plain {
		grid-template-columns: minmax(0, 1fr) 7.5rem auto;
		grid-template-areas: 'text sum actions';
	}
	.open {
		grid-area: text;
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		justify-content: stretch;
		gap: 0;
		min-width: 0;
		min-height: 2.75rem;
		align-content: center;
		padding: 0;
		border-radius: 8px;
		background: none;
		color: var(--text);
		box-shadow: none;
		text-align: left;
	}
	.open:hover {
		filter: none;
		box-shadow: none;
	}
	.open:hover .name {
		color: var(--accent-strong);
	}
	.open:focus-visible {
		box-shadow: var(--ring);
	}
	.name {
		font-weight: 600;
		font-size: 0.95rem;
	}
	.sub {
		color: var(--muted);
		font-size: 0.83rem;
		font-weight: 400;
	}
	.guess {
		grid-area: guess;
		display: flex;
		flex-direction: column;
		align-items: flex-end;
		gap: 0.15rem;
		min-width: 0;
	}
	.tag {
		max-width: 100%;
		padding: 0.2rem 0.65rem;
		border-radius: 999px;
		background: var(--surface-2);
		color: var(--muted);
		font-size: 0.8rem;
		font-weight: 600;
	}
	.conflict {
		color: var(--warn);
		font-size: 0.75rem;
		font-weight: 600;
		text-align: right;
	}
	.sum {
		grid-area: sum;
		font-weight: 650;
	}
	.actions {
		grid-area: actions;
		display: flex;
		align-items: center;
		justify-content: flex-end;
		gap: 0.35rem;
		min-width: 0;
	}
	.actions button,
	.actions :global(.select-trigger) {
		flex: none;
		min-height: 2.75rem;
		white-space: nowrap;
	}
	.actions :global(.select-trigger) {
		justify-content: center;
		padding: 0 1.1rem;
		border-radius: 999px;
		font-weight: 600;
		font-size: 0.92rem;
	}
	.actions :global(.select-trigger .value) {
		flex: none;
		color: inherit;
	}
	.actions :global(.select-trigger .chev) {
		display: none;
	}
	.change :global(.select-trigger) {
		background: transparent;
		color: var(--accent-strong);
		padding: 0 0.7rem;
	}
	.change :global(.select-trigger:hover) {
		background: var(--surface-2);
	}
	.reject {
		padding-inline: 0.7rem;
	}
	.row-error {
		grid-column: 1 / -1;
		margin: 0.2rem 0 0;
		color: var(--expense);
		font-size: 0.85rem;
	}
	.foot {
		display: flex;
		flex-wrap: wrap;
		gap: 0 1.5rem;
		padding: 0 1.25rem;
		border-top: 1px solid var(--border);
	}
	.foot button,
	.foot a {
		display: inline-flex;
		align-items: center;
		min-height: 2.75rem;
		font-size: 0.92rem;
		font-weight: 600;
	}
	.done {
		display: grid;
		justify-items: center;
		gap: 0.35rem;
		padding: 3rem 1.25rem;
		text-align: center;
		color: var(--accent-strong);
	}
	.done h2 {
		margin: 0.5rem 0 0;
		font-size: 1.15rem;
		color: var(--text);
	}
	.done p {
		margin: 0 0 0.75rem;
	}

	/* Narrow content (phones, or a narrow window next to the sidebar): the row wraps */
	@container main (max-width: 720px) {
		/* Three columns, so the buttons of the second line do not narrow the name in the first one */
		.item {
			grid-template-columns: minmax(0, 1fr) auto auto;
			grid-template-areas: 'text text sum' 'guess actions actions';
			gap: 0.35rem 0.5rem;
			padding: 0.65rem 0.9rem;
		}
		.actions {
			gap: 0.15rem;
		}
		.actions button {
			padding-inline: 0.85rem;
		}
		.change :global(.select-trigger) {
			padding: 0 0.5rem;
		}
		.item.plain,
		.item.order {
			grid-template-columns: minmax(0, 1fr) auto;
		}
		.item.plain {
			grid-template-columns: minmax(0, 1fr) auto;
			grid-template-areas: 'text sum' 'actions actions';
		}
		/* Two text buttons and an item name do not share a line on a phone */
		.item.order {
			grid-template-areas: 'text sum' 'guess guess' 'actions actions';
		}
		.guess {
			align-items: flex-start;
		}
		.conflict {
			text-align: left;
		}
		.foot {
			padding: 0 0.9rem;
		}
	}
</style>
