<!--
	Dialog to record a transaction by hand (e.g. a cash payment) or to edit such an entry.
	The user enters a positive amount; the sign comes from the expense/income choice.
-->
<script lang="ts">
	import { untrack } from 'svelte';
	import { api } from '#lib/api.ts';
	import { parseAmount } from '#lib/amount.ts';
	import { editableCategory } from '#lib/transactions/splits.ts';
	import CategorySelect from '#lib/categories/CategorySelect.svelte';
	import { DatePicker, Modal, RadioGroup, Select, type SelectOption } from '#lib/ui/index.ts';
	import { intlLocale, t } from '#lib/i18n/index.svelte.ts';
	import type { Account, Category, Transaction } from '#lib/types.ts';

	let {
		open,
		accounts,
		categories,
		transaction = null,
		onclose,
		onsaved
	}: {
		open: boolean;
		accounts: Account[];
		categories: Category[];
		/** The manual entry to edit; null records a new one */
		transaction?: Transaction | null;
		onclose: () => void;
		onsaved: (tx: Transaction) => void;
	} = $props();

	type Direction = 'expense' | 'income';

	const uid = $props.id();
	const today = () => {
		const d = new Date();
		const pad = (n: number) => String(n).padStart(2, '0');
		return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
	};

	// The entry as it was when the dialog opened: only fields changed against it are sent
	let initial = $state<Transaction | null>(null);
	let direction = $state<Direction>('expense');
	let amount = $state('');
	let payee = $state('');
	let date = $state('');
	/** null = the cash account, which may not exist yet */
	let accountId = $state<number | null>(null);
	let categoryId = $state<number | null>(null);
	let note = $state('');
	let saving = $state(false);
	let error = $state('');
	let amountInput = $state<HTMLInputElement>();

	function reset() {
		initial = transaction ? { ...transaction } : null;
		direction = initial && Number(initial.amount) > 0 ? 'income' : 'expense';
		const absolute = initial?.amount.replace('-', '') ?? '';
		amount = intlLocale().startsWith('de') ? absolute.replace('.', ',') : absolute;
		payee = initial?.payee ?? '';
		date = initial?.booking_date ?? today();
		accountId = initial?.account_id ?? null;
		categoryId = initial ? editableCategory(initial) : null;
		note = initial?.note ?? '';
		saving = false;
		error = '';
	}

	$effect.pre(() => {
		if (open) untrack(reset);
	});

	// After the dialog has taken the focus itself
	$effect(() => {
		if (!open) return;
		const frame = requestAnimationFrame(() => amountInput?.focus());
		return () => cancelAnimationFrame(frame);
	});

	let cashAccounts = $derived(accounts.filter((a) => a.is_cash));
	let selectedId = $derived(accountId ?? cashAccounts[0]?.id ?? null);
	let selected = $derived(accounts.find((a) => a.id === selectedId));
	let accountOptions = $derived<SelectOption<number | null>[]>([
		...(cashAccounts.length ? [] : [{ value: null, label: t('manual.newCashAccount') }]),
		...[...cashAccounts, ...accounts.filter((a) => !a.is_cash)].map((a) => ({ value: a.id, label: a.name }))
	]);
	let showCashHint = $derived(!initial && selectedId === (cashAccounts[0]?.id ?? null));

	let currencySign = $derived(
		new Intl.NumberFormat(intlLocale(), { style: 'currency', currency: selected?.currency ?? 'EUR' })
			.formatToParts(0)
			.find((p) => p.type === 'currency')?.value
	);

	let parsed = $derived(parseAmount(amount));
	let valid = $derived(parsed !== null && payee.trim() !== '' && date !== '');

	let directionOptions = $derived<SelectOption<Direction>[]>([
		{ value: 'expense', label: t('categories.kind.expense') },
		{ value: 'income', label: t('categories.kind.income') }
	]);

	function changes(signed: string, before: Transaction): Record<string, unknown> {
		const body: Record<string, unknown> = {};
		if (date !== before.booking_date) body.booking_date = date;
		if (Number(signed) !== Number(before.amount)) body.amount = signed;
		if (payee.trim() !== before.payee) body.payee = payee.trim();
		if (selectedId !== before.account_id) body.account_id = selectedId;
		if (note !== before.note) body.note = note;
		// Sending the category marks it as assigned by hand, and replaces the shares of a split
		if (categoryId !== editableCategory(before)) body.category_id = categoryId;
		return body;
	}

	async function save(e: SubmitEvent) {
		e.preventDefault();
		if (!valid || saving) return;
		const signed = direction === 'expense' ? `-${parsed}` : parsed!;
		saving = true;
		error = '';
		try {
			if (initial) {
				const body = changes(signed, initial);
				if (!Object.keys(body).length) return onclose();
				const res = await api<{ transaction: Transaction }>(`/transactions/${initial.id}`, { method: 'PATCH', body });
				onsaved(res.transaction);
			} else {
				const body = {
					account_id: selectedId,
					booking_date: date,
					amount: signed,
					payee: payee.trim(),
					note,
					category_id: categoryId
				};
				onsaved(await api<Transaction>('/transactions', { method: 'POST', body }));
			}
		} catch (err) {
			error = (err as Error).message;
		} finally {
			saving = false;
		}
	}
</script>

<Modal {open} title={initial ? t('manual.editTitle') : t('manual.new')} width="28rem" closable={!saving} backdropClose={false} {onclose}>
	<form id="{uid}-form" onsubmit={save}>
		{#if error}<div class="error" role="alert">{error}</div>{/if}

		<RadioGroup options={directionOptions} bind:value={direction} label={t('manual.direction')} class="direction" />

		<label>
			{t('manual.amount')}
			<span class="amount-field">
				<input
					bind:this={amountInput}
					bind:value={amount}
					type="text"
					inputmode="decimal"
					autocomplete="off"
					required
					aria-invalid={amount.trim() !== '' && parsed === null}
				/>
				<span class="sign" aria-hidden="true">{currencySign}</span>
			</span>
			{#if amount.trim() !== '' && parsed === null}<span class="invalid">{t('manual.amountInvalid')}</span>{/if}
		</label>

		<label>
			{t('manual.description')}
			<input bind:value={payee} type="text" required maxlength="255" autocomplete="off" />
		</label>

		<div class="field">
			{t('manual.date')}
			<DatePicker bind:value={date} label={t('manual.date')} clearable={false} />
		</div>

		<div class="field">
			{t('common.account')}
			<Select options={accountOptions} value={selectedId} label={t('common.account')} onchange={(v) => (accountId = v)} />
			{#if showCashHint}<p class="muted hint">{t('manual.cashHint')}</p>{/if}
		</div>

		<div class="field">
			<span>{t('common.category')} <span class="muted">({t('common.optional')})</span></span>
			<CategorySelect
				{categories}
				bind:value={categoryId}
				empty={initial?.category_source === 'split' ? t('manual.categoryKeepSplit') : t('manual.categoryAuto')}
			/>
		</div>

		<label>
			<span>{t('detail.note')} <span class="muted">({t('common.optional')})</span></span>
			<textarea bind:value={note} rows="2"></textarea>
		</label>
	</form>
	{#snippet footer()}
		<button type="button" class="ghost" disabled={saving} onclick={onclose}>{t('common.cancel')}</button>
		<button form="{uid}-form" disabled={!valid || saving}>{saving ? t('common.saving') : t('common.save')}</button>
	{/snippet}
</Modal>

<style>
	form {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: 0.9rem;
	}
	form .error {
		margin: 0;
	}
	form :global(.direction) {
		display: grid;
	}
	form input,
	form textarea {
		width: 100%;
		min-width: 0;
		font-weight: 400;
		color: var(--text);
	}
	textarea {
		resize: vertical;
	}
	.field :global(.select-trigger) {
		width: 100%;
		font-weight: 400;
	}
	.amount-field {
		position: relative;
		display: flex;
		align-items: center;
	}
	.amount-field input {
		padding-right: 3rem !important;
		font-size: 1.25rem;
		font-variant-numeric: tabular-nums;
	}
	.sign {
		position: absolute;
		right: 0.9rem;
		font-size: 1rem;
		pointer-events: none;
	}
	.invalid {
		color: var(--expense);
		font-weight: 450;
	}
	.hint {
		margin: 0;
		font-weight: 450;
		overflow-wrap: anywhere;
	}
</style>
