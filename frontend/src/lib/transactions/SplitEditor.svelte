<!--
	Dialog to split a transaction into shares, or to review the items of a receipt before they become
	shares. The amounts of all rows must add up to the booked amount. Mount it only while it is open:
	the rows are taken from the props once.
-->
<script lang="ts">
	import { untrack } from 'svelte';
	import { receiptFileUrl, saveReceiptItems, saveSplits } from '#lib/api.ts';
	import CategorySelect from '#lib/categories/CategorySelect.svelte';
	import { Modal } from '#lib/ui/index.ts';
	import { day, money } from '#lib/format.ts';
	import { getLocale, t } from '#lib/i18n/index.svelte.ts';
	import {
		assignRest,
		emptyRow,
		fillFirst,
		fromCents,
		isNegative,
		parseAmount,
		problem,
		remaining,
		rowsFromItems,
		rowsFromShares,
		signOf,
		toCents,
		toggleSign,
		toShares,
		type Problem,
		type Row
	} from '#lib/transactions/splits.ts';
	import type { Category, Receipt, Transaction } from '#lib/types.ts';
	import Plus from '@lucide/svelte/icons/plus';
	import Sparkles from '@lucide/svelte/icons/sparkles';
	import TriangleAlert from '@lucide/svelte/icons/triangle-alert';
	import X from '@lucide/svelte/icons/x';

	let {
		tx,
		categories,
		receipt = null,
		onclose,
		onsaved
	}: {
		tx: Transaction;
		categories: Category[];
		/** Review the items of this receipt instead of editing the shares */
		receipt?: Receipt | null;
		onclose: () => void;
		onsaved: (tx: Transaction, receipt: Receipt | null) => void;
	} = $props();

	const decimal = getLocale() === 'de' ? ',' : '.';
	const mode = untrack(() => (receipt ? 'receipt' : 'split'));
	const sign = untrack(() => signOf(tx.amount));
	let total = $derived(toCents(tx.amount) * sign);
	const shown = (cents: number) => money(cents / 100, tx.currency);

	function initialRows(): Row[] {
		if (receipt) {
			const rows = rowsFromItems(receipt.items, sign, decimal);
			return rows.length ? rows : [emptyRow(0)];
		}
		if (tx.splits.length) return rowsFromShares(tx.splits, sign, decimal);
		return fillFirst(total, [emptyRow(0, tx.category_id), emptyRow(1)], decimal);
	}

	let rows = $state(untrack(initialRows));
	let nextKey = untrack(() => rows.length);
	// A new split: the first row holds the rest until the user types into it
	let autoFirst = untrack(() => !receipt && !tx.splits.length);
	let saving = $state(false);
	let error = $state('');

	let rest = $derived(remaining(total, rows));
	let blocker = $derived(problem(mode, total, rows));
	const REASONS: Record<Problem, 'needRows' | 'needItem' | 'needAmount' | 'needName' | 'needCategory' | 'needBalance'> = {
		fewRows: mode === 'split' ? 'needRows' : 'needItem',
		amount: 'needAmount',
		name: 'needName',
		category: 'needCategory',
		difference: 'needBalance'
	};
	let differs = $derived(receipt?.total != null && toCents(receipt.total) !== toCents(tx.amount));
	let fillValue = $state<number | null>(null);

	function amountTyped(index: number) {
		if (index === 0) autoFirst = false;
		else if (autoFirst) rows = fillFirst(total, rows, decimal);
	}

	/** Phone keypads have no minus key */
	function flipSign(index: number) {
		rows[index].amount = toggleSign(rows[index].amount);
		amountTyped(index);
	}

	function removeRow(index: number) {
		rows.splice(index, 1);
		if (index === 0) autoFirst = false;
		else if (autoFirst) rows = fillFirst(total, rows, decimal);
	}

	const addRow = () => rows.push(emptyRow(nextKey++));

	function assign() {
		autoFirst = false;
		rows = assignRest(total, rows, nextKey++, decimal);
	}

	function fillCategory(category: number | null) {
		if (category === null) return;
		for (const r of rows) if (r.category_id === null) r.category_id = category;
		fillValue = null;
	}

	async function save() {
		if (blocker || saving) return;
		saving = true;
		error = '';
		try {
			if (receipt) {
				const items = rows.map((r) => ({
					name: r.name.trim(),
					quantity: r.quantity,
					amount: fromCents((parseAmount(r.amount) ?? 0) * sign),
					category_id: r.category_id
				}));
				const res = await saveReceiptItems(receipt.id, items);
				onsaved(res.transaction, res.receipt);
			} else {
				onsaved(await saveSplits(tx.id, toShares(rows, sign)), null);
			}
			onclose();
		} catch (e) {
			error = (e as Error).message;
		} finally {
			saving = false;
		}
	}
</script>

<Modal
	open
	title={mode === 'split' ? t('split.title') : receipt?.applied ? t('split.viewTitle') : t('split.reviewTitle')}
	width="48rem"
	backdropClose={false}
	{onclose}
>
	{#if receipt}
		<div class="receipt-head">
			<strong class="clamp-2">{receipt.merchant || receipt.filename}</strong>
			<span class="muted small">
				{#if receipt.receipt_date}{day(receipt.receipt_date)}{/if}
				{#if receipt.receipt_date && receipt.total !== null}·{/if}
				{#if receipt.total !== null}{t('split.receiptTotal', { amount: shown(toCents(receipt.total) * sign) })}{/if}
			</span>
			<a class="small" href={receiptFileUrl(receipt.id)} target="_blank" rel="external noopener">{t('split.openReceipt')}</a>
		</div>
		{#if receipt.read_by === 'ocr'}<p class="muted small intro">{t('split.fromPhoto')}</p>{/if}
		{#if differs}
			<div class="warn">
				<TriangleAlert size={18} />
				<span>{t('split.totalDiffers', { receipt: shown(toCents(receipt.total ?? '0') * sign), booked: shown(total) })}</span>
			</div>
		{/if}
		{#if !receipt.items.length}<p class="muted small">{t('split.noItems')}</p>{/if}
	{/if}
	<p class="muted small intro">{t('split.minusHint')}</p>

	{#if mode === 'receipt' && rows.length > 1 && rows.some((r) => r.category_id === null)}
		<div class="field fill">
			{t('split.fillCategory')}
			<CategorySelect {categories} bind:value={fillValue} empty={t('categorySelect.choose')} onchange={fillCategory} />
		</div>
	{/if}

	<ul class="rows">
		{#each rows as r, i (r.key)}
			<li>
				<input
					class="name"
					type="text"
					maxlength="255"
					bind:value={r.name}
					title={r.name}
					placeholder={mode === 'split' ? t('split.description') : t('split.itemName')}
					aria-label={mode === 'split' ? t('split.description') : t('split.itemName')}
				/>
				<div class="money">
					<button
						type="button"
						class="ghost sign"
						disabled={r.amount.trim() === ''}
						aria-pressed={isNegative(r.amount)}
						aria-label={t('split.negate')}
						title={t('split.negate')}
						onclick={() => flipSign(i)}
					>
						±
					</button>
					<input
						class:bad={r.amount.trim() !== '' && parseAmount(r.amount) === null}
						type="text"
						inputmode="decimal"
						autocomplete="off"
						bind:value={r.amount}
						oninput={() => amountTyped(i)}
						placeholder={t('split.amount')}
						aria-label={t('split.amount')}
					/>
				</div>
				<div class="category">
					<CategorySelect {categories} bind:value={r.category_id} empty={t('categorySelect.choose')} onchange={() => (r.learned = false)} />
				</div>
				<button
					type="button"
					class="ghost icon remove"
					onclick={() => removeRow(i)}
					aria-label={t('split.removeRow', { number: i + 1 })}
					title={t('split.removeRow', { number: i + 1 })}
				>
					<X size={16} />
				</button>
				{#if r.learned || (r.quantity !== null && Number(r.quantity) !== 1)}
					<span class="meta">
						{#if r.quantity !== null && Number(r.quantity) !== 1}
							<span>{t('split.quantity', { quantity: Number(r.quantity) })}</span>
						{/if}
						{#if r.learned}<span class="learned"><Sparkles size={12} /> {t('split.learned')}</span>{/if}
					</span>
				{/if}
			</li>
		{/each}
	</ul>
	<button type="button" class="secondary add" onclick={addRow}><Plus size={16} /> {t('split.addRow')}</button>

	{#snippet footer()}
		<div class="status" aria-live="polite">
			<span>{t('split.booked', { amount: shown(total) })}</span>
			{#if rest === 0}
				<span class="good">{t('split.balanced')}</span>
			{:else}
				<strong class="off">{t(rest > 0 ? 'split.missing' : 'split.tooMuch', { amount: shown(Math.abs(rest)) })}</strong>
				<button type="button" class="secondary assign" onclick={assign}>{t('split.assignRest')}</button>
			{/if}
		</div>
		{#if error}<div class="error full">{error}</div>{/if}
		{#if blocker}<span class="reason muted small">{t(`split.${REASONS[blocker]}`)}</span>{/if}
		<button type="button" class="ghost" onclick={onclose}>{t('common.cancel')}</button>
		<button type="button" disabled={blocker !== null || saving} onclick={save}>
			{saving ? t('common.saving') : t('common.save')}
		</button>
	{/snippet}
</Modal>

<style>
	.receipt-head {
		display: grid;
		gap: 0.1rem;
		margin-bottom: 0.6rem;
		overflow-wrap: anywhere;
	}
	.receipt-head a {
		justify-self: start;
	}
	.intro {
		margin: 0 0 0.6rem;
	}
	.fill {
		margin-bottom: 0.6rem;
		max-width: 20rem;
	}
	.fill :global(.select-trigger) {
		width: 100%;
	}
	.rows {
		list-style: none;
		margin: 0;
		padding: 0;
	}
	li {
		display: grid;
		grid-template-columns: minmax(0, 1fr) 7.25rem minmax(0, 14rem) 2.4rem;
		grid-template-areas: 'name money category remove';
		gap: 0.3rem 0.5rem;
		align-items: center;
		padding: 0.45rem 0;
	}
	li + li {
		border-top: 1px solid var(--border);
	}
	input {
		width: 100%;
		min-width: 0;
		font-size: 0.9rem;
		text-overflow: ellipsis;
	}
	.name {
		grid-area: name;
	}
	.money {
		grid-area: money;
		position: relative;
		min-width: 0;
	}
	.money input {
		padding-left: 2.1rem !important;
		padding-right: 0.6rem !important;
		text-align: right;
		font-variant-numeric: tabular-nums;
	}
	.sign {
		position: absolute;
		top: 50%;
		left: 0.2rem;
		transform: translateY(-50%);
		width: 1.8rem;
		height: 1.8rem;
		padding: 0;
		font-size: 1rem;
	}
	/* The global press effect would drop the centering */
	.sign:active {
		transform: translateY(-50%);
	}
	.sign[aria-pressed='true'] {
		background: var(--accent-soft);
		color: var(--accent-strong);
	}
	.money input.bad {
		border-color: var(--expense) !important;
	}
	.category {
		grid-area: category;
		min-width: 0;
	}
	.category :global(.select-trigger) {
		width: 100%;
		font-size: 0.9rem;
	}
	.remove {
		grid-area: remove;
	}
	.meta {
		grid-row: 2;
		grid-column: 1 / -1;
		display: flex;
		flex-wrap: wrap;
		gap: 0.2rem 0.75rem;
		font-size: 0.75rem;
		color: var(--muted);
	}
	.learned {
		display: inline-flex;
		align-items: center;
		gap: 0.25rem;
		color: var(--accent-strong);
	}
	.add {
		margin-top: 0.6rem;
	}
	.status {
		flex: 1 0 100%;
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 0.3rem 0.75rem;
		font-size: 0.9rem;
		font-variant-numeric: tabular-nums;
	}
	.good {
		color: var(--income);
		font-weight: 600;
	}
	.off {
		color: var(--warn);
	}
	.assign {
		padding: 0.35rem 0.8rem;
		font-size: 0.82rem;
	}
	.full {
		flex: 1 0 100%;
		margin: 0;
	}
	.reason {
		flex: 1 1 10rem;
		min-width: 0;
	}
	@media (max-width: 639px) {
		li {
			grid-template-columns: 7.25rem minmax(0, 1fr) 2.4rem;
			grid-template-areas:
				'name name remove'
				'money category category';
		}
		.meta {
			grid-row: 3;
		}
		.reason {
			flex-basis: 100%;
		}
	}
</style>
