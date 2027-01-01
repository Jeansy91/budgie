<script lang="ts">
	import { page } from '$app/state';
	import { tick } from 'svelte';
	import { SvelteMap } from 'svelte/reactivity';
	import { getRecurringReport, listAccounts, listCategories, setRecurringHidden } from '#lib/api.ts';
	import { categoryColors, NONE_COLOR } from '#lib/colors.ts';
	import { currentMonth, day, money, percent } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import OverviewHead from '#lib/overview/OverviewHead.svelte';
	import ReportViews from '#lib/reports/ReportViews.svelte';
	import { incomeShare, paymentsLink, priceSentence, totals, withChoices } from '#lib/reports/fixed.ts';
	import type { Account, RecurringItem, RecurringReport } from '#lib/types.ts';
	import { Select, type SelectOption } from '#lib/ui/index.ts';
	import ChevronDown from '@lucide/svelte/icons/chevron-down';

	let month = $derived(page.url.searchParams.get('month') ?? currentMonth());
	let accountId = $state('');
	let accounts = $state<Account[]>([]);
	let accountOptions = $derived<SelectOption<string>[]>([
		{ value: '', label: t('transactions.allAccounts') },
		...accounts.map((a) => ({ value: String(a.id), label: a.name, hint: a.iban ? '…' + a.iban.slice(-4) : undefined }))
	]);
	let colors = $state(new Map<number, string>());
	let error = $state('');
	// Kept apart from loading errors, so that reloading does not take the message away
	let saveError = $state('');
	let hiddenOpen = $state(false);
	let hiddenToggle = $state<HTMLButtonElement>();

	listAccounts()
		.then((a) => (accounts = a))
		.catch((e) => (error = e.message));
	listCategories()
		.then((tree) => (colors = categoryColors(tree)))
		.catch((e) => (error = e.message));

	// Choices to hide or show that an answer of the server may not know of yet
	const choices = new SvelteMap<number, boolean>();
	// Those that are saved: an answer asked for from now on includes them
	// eslint-disable-next-line svelte/prefer-svelte-reactivity -- only read when a request starts
	const saved = new Set<number>();
	let version = $state(0);

	// The report together with what it was asked for, so a late answer is never shown for another choice
	let result = $state<{ key: string; report: RecurringReport } | null>(null);
	let key = $derived(`${month}|${accountId}`);
	$effect(() => {
		void version;
		const asked = month;
		const account = accountId;
		const requested = key;
		const included = [...saved];
		let stale = false;
		getRecurringReport(asked, account)
			.then((report) => {
				if (stale) return;
				for (const id of included) {
					choices.delete(id);
					saved.delete(id);
				}
				result = { key: requested, report };
				error = '';
			})
			.catch((e) => {
				if (stale) return;
				result = null;
				error = e.message;
			});
		return () => (stale = true);
	});

	// While the next answer is on its way the previous one stays, dimmed
	let report = $derived(result?.report);
	let items = $derived(report ? withChoices(report.items, choices) : []);
	let shown = $derived(items.filter((i) => !i.hidden));
	let hidden = $derived(items.filter((i) => i.hidden));
	let sums = $derived(totals(items));
	let part = $derived(incomeShare(sums.perMonth, report?.income_average ?? null));

	// Saves go out one after the other, so the server gets them in the order they were chosen
	let queue: Promise<unknown> = Promise.resolve();
	// The newest save per transaction; only that one settles what is shown
	// eslint-disable-next-line svelte/prefer-svelte-reactivity -- not shown
	const newest = new Map<number, symbol>();

	async function setHidden(item: RecurringItem, value: boolean) {
		const id = item.transaction_id;
		const call = Symbol();
		newest.set(id, call);
		saveError = '';
		saved.delete(id);
		choices.set(id, value);
		const request = queue.then(() => setRecurringHidden(id, value));
		queue = request.catch(() => {});
		// The button is gone with its row; the section of the hidden ones is the place to undo
		await tick();
		hiddenToggle?.focus();
		try {
			await request;
		} catch (e) {
			saveError = (e as Error).message;
			if (newest.get(id) === call) choices.set(id, !value);
		}
		if (newest.get(id) === call) saved.add(id);
		version++;
	}

	const accountName = (id: number) => (accountId || accounts.length < 2 ? '' : (accounts.find((a) => a.id === id)?.name ?? ''));
	const details = (item: RecurringItem) =>
		[
			t(`reports.rhythm.${item.rhythm}`),
			item.category_name ?? t('reports.noCategory'),
			t('reports.lastPaid', { date: day(item.last_date) }),
			accountName(item.account_id)
		]
			.filter(Boolean)
			.join(' · ');
</script>

<svelte:head><title>{t('reports.tab')} · Budgie</title></svelte:head>

<OverviewHead {month}>
	{#snippet controls()}
		{#if accounts.length > 1}
			<Select options={accountOptions} bind:value={accountId} label={t('common.account')} />
		{/if}
	{/snippet}
</OverviewHead>
<ReportViews {month} />

{#if error}<div class="error" role="alert">{error}</div>{/if}
{#if saveError}<div class="error" role="alert">{saveError}</div>{/if}

{#snippet rows(list: RecurringItem[])}
	<ul>
		{#each list as item (item.transaction_id)}
			<li>
				<a href={paymentsLink(item)}>
					<span class="dot" style:background={colors.get(item.category_id ?? -1) ?? NONE_COLOR} aria-hidden="true"></span>
					<span class="text">
						<span class="name">{item.name}</span>
						<span class="small muted">{details(item)}</span>
						{#if item.price_change}
							<span class="small" class:rise={Number(item.price_change.now) > Number(item.price_change.before)}>
								{priceSentence(item.price_change)}
							</span>
						{/if}
					</span>
					<span class="figures">
						<strong>{money(item.amount)}</strong>
						{#if item.rhythm !== 'monthly'}
							<span class="small muted">{t('reports.monthlyPart', { amount: money(item.monthly_amount) })}</span>
						{/if}
					</span>
				</a>
				<button
					type="button"
					class="link small choose"
					aria-label={t(item.hidden ? 'reports.unhideName' : 'reports.hideName', { name: item.name })}
					onclick={() => setHidden(item, !item.hidden)}
				>
					{t(item.hidden ? 'reports.unhide' : 'reports.hide')}
				</button>
			</li>
		{/each}
	</ul>
{/snippet}

{#if report}
	<div class:stale={result!.key !== key} aria-busy={result!.key !== key}>
		{#if items.length}
			<section class="tiles">
				<div class="card tile">
					<h2>{t('reports.fixedTotal')}</h2>
					<strong>{money(sums.perMonth)}</strong>
					<span class="small muted">{t('reports.fixedTotalNote')}</span>
				</div>
				{#if part !== null}
					<div class="card tile">
						<h2>{t('reports.incomeShare')}</h2>
						<strong>{percent(part)}</strong>
						<span class="small muted">{t('reports.incomeShareNote', { amount: money(report.income_average) })}</span>
					</div>
				{/if}
				<div class="card tile">
					<h2>{t('reports.pricier')}</h2>
					<strong>{sums.priceRises}</strong>
					<span class="small muted">{t('reports.pricierNote')}</span>
				</div>
			</section>
		{/if}

		<section class="card">
			<h2>{t('reports.recurringTitle')}</h2>
			<p class="small muted intro">{t('reports.recurringNote')}</p>
			<p class="small muted intro">{t('reports.asOf', { date: day(report.reference) })}</p>
			{#if shown.length}
				{@render rows(shown)}
			{:else}
				<p class="muted empty">{t(hidden.length ? 'reports.allHidden' : 'reports.recurringEmpty')}</p>
			{/if}
		</section>

		{#if hidden.length}
			<section class="card">
				<h2 class="fold">
					<button
						type="button"
						class="ghost"
						aria-expanded={hiddenOpen}
						bind:this={hiddenToggle}
						onclick={() => (hiddenOpen = !hiddenOpen)}
					>
						{t('reports.hiddenSection', { count: hidden.length })}
						<ChevronDown size={16} />
					</button>
				</h2>
				{#if hiddenOpen}
					<p class="small muted intro">{t('reports.hiddenNote')}</p>
					{@render rows(hidden)}
				{/if}
			</section>
		{/if}
	</div>
{/if}

<style>
	.stale {
		opacity: 0.55;
	}
	.tiles {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(min(15rem, 100%), 1fr));
		gap: 1rem;
		margin-bottom: 1rem;
	}
	.tile {
		display: flex;
		flex-direction: column;
		gap: 0.2rem;
		margin: 0;
		min-width: 0;
	}
	.tile h2 {
		margin: 0;
		font-size: 0.8rem;
		font-weight: 550;
		color: var(--muted);
	}
	.tile strong {
		font-size: 1.45rem;
		font-weight: 700;
		font-variant-numeric: tabular-nums;
	}
	.card h2 {
		margin-bottom: 0.5rem;
	}
	.intro {
		margin: 0 0 0.5rem;
	}
	.empty {
		margin: 1rem 0 0;
	}
	.fold {
		margin: 0;
	}
	.card h2.fold {
		margin: 0;
	}
	.fold button {
		margin-left: -0.6rem;
		font-size: 1rem;
		color: var(--text);
	}
	.fold button[aria-expanded='true'] :global(svg) {
		transform: rotate(180deg);
	}
	.fold + .intro {
		margin-top: 0.5rem;
	}
	ul {
		list-style: none;
		margin: 0;
		padding: 0;
	}
	li {
		display: flex;
		flex-direction: column;
		align-items: flex-end;
		padding: 0.35rem 0;
		border-bottom: 1px solid var(--border);
	}
	li:last-child {
		border-bottom: 0;
	}
	a {
		display: grid;
		grid-template-columns: auto minmax(0, 1fr) auto;
		gap: 0.15rem 0.65rem;
		align-self: stretch;
		align-items: start;
		padding: 0.35rem 0.5rem;
		margin: 0 -0.5rem;
		border-radius: 10px;
		color: var(--text);
		text-decoration: none;
	}
	a:hover {
		background: var(--surface-2);
	}
	.dot {
		margin-top: 0.4rem;
	}
	.text,
	.figures {
		display: flex;
		flex-direction: column;
		gap: 0.1rem;
		overflow-wrap: anywhere;
	}
	.figures {
		align-items: flex-end;
		font-variant-numeric: tabular-nums;
		white-space: nowrap;
	}
	.name {
		font-weight: 600;
	}
	.rise {
		color: var(--warn);
		font-weight: 550;
	}
	.choose {
		min-height: 2rem;
		font-size: 0.85rem;
		flex: none;
	}
	/* On phones everything below the name uses the width under the amount too */
	@media (max-width: 39.99rem) {
		.text {
			display: contents;
		}
		.text > span {
			grid-column: 2 / -1;
		}
		.text > .name {
			grid-column: 2;
			grid-row: 1;
			overflow-wrap: anywhere;
		}
		.figures {
			grid-column: 3;
			grid-row: 1;
		}
		.dot {
			grid-row: 1;
		}
	}
	@media (min-width: 40rem) {
		li {
			flex-direction: row;
			align-items: center;
			gap: 1.25rem;
		}
		a {
			flex: 1;
			min-width: 0;
		}
		/* "Ausblenden" and "Wieder anzeigen" differ in length */
		.choose {
			min-width: 7.5rem;
			justify-content: flex-end;
		}
	}
</style>
