<!--
	"Details" section of the transaction panel: every stored field, e.g. the SEPA data,
	the account and where the entry came from.
-->
<script lang="ts">
	import { dateTime, day, iban, money, monthLabel } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import type { TransactionDetail } from '#lib/types.ts';
	import CloudDownload from '@lucide/svelte/icons/cloud-download';
	import FileSpreadsheet from '@lucide/svelte/icons/file-spreadsheet';
	import PencilLine from '@lucide/svelte/icons/pencil-line';

	let {
		tx,
		budgetMonth
	}: {
		tx: TransactionDetail;
		/** The month the transaction counts for (YYYY-MM) */
		budgetMonth: string;
	} = $props();

	let counterpartLabel = $derived(Number(tx.amount) > 0 ? t('detail.payer') : t('detail.payee'));
	let hasSepa = $derived(!!(tx.counterparty_iban || tx.counterparty_bic || tx.mandate_id || tx.creditor_id || tx.end_to_end_ref));
	let sourceName = $derived.by(() => {
		if (tx.is_manual) return t('detail.sourceManual');
		if (!tx.import_batch) return t('detail.sourceUnknown');
		return tx.import_batch.source === 'fints' ? t('detail.sourceFints') : t('detail.sourceCsv');
	});
</script>

<!-- Details -->
<section>
	<h3>{t('detail.details')}</h3>
	<dl>
		<dt>{t('detail.bookingDate')}</dt>
		<dd>{day(tx.booking_date)}</dd>
		{#if tx.value_date}
			<dt>{t('detail.valueDate')}</dt>
			<dd>{day(tx.value_date)}</dd>
		{/if}
		<dt>{t('detail.budgetMonth')}</dt>
		<dd>{monthLabel(budgetMonth)}</dd>
		{#if tx.balance_after !== null}
			<dt>{t('detail.balanceAfter')}</dt>
			<dd>{money(tx.balance_after)}</dd>
		{/if}
		{#if tx.booking_text}
			<dt>{t('detail.bookingText')}</dt>
			<dd>{tx.booking_text}</dd>
		{/if}
		{#if tx.payee}
			<dt>{counterpartLabel}</dt>
			<dd>{tx.payee}</dd>
		{/if}
		{#if tx.counterparty_iban}
			<dt>IBAN</dt>
			<dd class="mono">{iban(tx.counterparty_iban)}</dd>
		{/if}
		{#if tx.counterparty_bic}
			<dt>BIC</dt>
			<dd class="mono">{tx.counterparty_bic}</dd>
		{/if}
		{#if tx.mandate_id}
			<dt>{t('detail.mandateId')}</dt>
			<dd class="mono">{tx.mandate_id}</dd>
		{/if}
		{#if tx.creditor_id}
			<dt>{t('detail.creditorId')}</dt>
			<dd class="mono">{tx.creditor_id}</dd>
		{/if}
		{#if tx.end_to_end_ref}
			<dt>{t('detail.endToEnd')}</dt>
			<dd class="mono">{tx.end_to_end_ref}</dd>
		{/if}
		<dt>{t('common.account')}</dt>
		<dd>
			{tx.account.name}
			{#if tx.account.iban}<span class="mono faint">{iban(tx.account.iban)}</span>{/if}
		</dd>
		<dt>{t('detail.source')}</dt>
		<dd class="source">
			{#if tx.is_manual}
				<PencilLine size={15} />
			{:else if tx.import_batch?.source === 'fints'}
				<CloudDownload size={15} />
			{:else}
				<FileSpreadsheet size={15} />
			{/if}
			<span>
				{sourceName}
				{#if tx.import_batch?.filename}<span class="faint">{tx.import_batch.filename}</span>{/if}
			</span>
		</dd>
		<dt>{tx.is_manual ? t('detail.enteredAt') : t('detail.importedAt')}</dt>
		<dd>{dateTime(tx.import_batch?.created_at ?? tx.created_at)}</dd>
	</dl>
	{#if !hasSepa && tx.import_batch?.source === 'ing_csv'}
		<p class="hint">
			{t('detail.csvNoSepa')}
		</p>
	{/if}
</section>

<style>
	section {
		padding: 1rem 0;
	}
	/* The panel's "section + section" rule does not reach across components */
	:global(.orders) + section {
		border-top: 1px solid var(--border);
	}
	h3 {
		margin: 0 0 0.65rem;
		font-size: 0.72rem;
		font-weight: 650;
		text-transform: uppercase;
		letter-spacing: 0.06em;
		color: var(--faint);
	}
	.hint {
		margin: 0.6rem 0 0;
		font-size: 0.8rem;
		color: var(--muted);
	}
	dl {
		display: grid;
		grid-template-columns: minmax(7.5rem, auto) 1fr;
		gap: 0.55rem 1rem;
		margin: 0;
		font-size: 0.88rem;
	}
	dt {
		color: var(--muted);
	}
	dd {
		margin: 0;
		min-width: 0;
		overflow-wrap: anywhere;
		user-select: text;
	}
	.mono {
		font-family: ui-monospace, 'SF Mono', 'Cascadia Mono', Menlo, Consolas, monospace;
		font-size: 0.84rem;
		letter-spacing: 0.01em;
	}
	.faint {
		display: block;
		color: var(--muted);
		font-size: 0.8rem;
	}
	.source {
		display: flex;
		align-items: flex-start;
		gap: 0.4rem;
	}
	.source :global(svg) {
		flex: none;
		margin-top: 0.15rem;
		color: var(--muted);
	}
	.source > span {
		min-width: 0;
	}
	@media (max-width: 760px) {
		dl {
			grid-template-columns: minmax(0, 7.5rem) 1fr;
			gap: 0.5rem 0.75rem;
		}
		.mono {
			font-size: 0.8rem;
		}
	}
	@media (max-width: 380px) {
		dl {
			grid-template-columns: 1fr;
			gap: 0.1rem;
		}
		dd + dt {
			margin-top: 0.55rem;
		}
	}
</style>
