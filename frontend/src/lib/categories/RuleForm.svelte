<!--
	"Rule from this transaction" section of the transaction panel.
	The panel keeps this component mounted while it loads another transaction, so the form
	values keep their previous lifetime; only the form is closed on a switch.
-->
<script lang="ts">
	import { createRule } from '#lib/api.ts';
	import CategorySelect from '#lib/categories/CategorySelect.svelte';
	import { fieldOptions, matchOptions, ruleMatches } from '#lib/categories/rules.ts';
	import { Select, Switch } from '#lib/ui/index.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import type { Category, Rule, TransactionDetail } from '#lib/types.ts';
	import Check from '@lucide/svelte/icons/check';
	import Info from '@lucide/svelte/icons/info';
	import Plus from '@lucide/svelte/icons/plus';

	let {
		id,
		tx,
		categories,
		oncreated,
		onerror
	}: {
		id: number;
		/** null while the transaction is loading */
		tx: TransactionDetail | null;
		categories: Category[];
		/** A rule was created; the message tells what happened */
		oncreated: (notice: string) => Promise<void>;
		/** Show a problem in the panel */
		onerror: (message: string) => void;
	} = $props();

	let ruleOpen = $state(false);
	let rule = $state({
		field: 'payee' as Rule['field'],
		match_type: 'contains' as Rule['match_type'],
		pattern: '',
		category_id: null as number | null,
		apply: true
	});
	let ruleFieldOptions = $derived(fieldOptions());
	let ruleMatchOptions = $derived(matchOptions());
	const defaultPattern = (field: Rule['field']) => (!tx ? '' : field === 'purpose' ? tx.purpose : tx.payee || tx.purpose);

	$effect(() => {
		void id;
		ruleOpen = false;
	});

	function openRule() {
		if (!tx) return;
		rule = {
			field: tx.payee ? (Number(tx.amount) > 0 ? 'sender' : 'payee') : 'purpose',
			match_type: 'contains',
			pattern: '',
			// A split has no single category to take over
			category_id: tx.category_source === 'split' ? null : (tx.category_id ?? tx.suggested_category_id),
			apply: true
		};
		rule.pattern = defaultPattern(rule.field);
		previousField = rule.field;
		ruleOpen = true;
	}

	let previousField: Rule['field'] = 'payee';
	function changeField(field: Rule['field']) {
		// Swap the prefilled text along with the field, unless it was edited
		if (rule.pattern === defaultPattern(previousField)) rule.pattern = defaultPattern(field);
		previousField = field;
	}

	let ruleMatchesThis = $derived(tx ? ruleMatches(rule, tx) : false);

	async function submitRule(e: SubmitEvent) {
		e.preventDefault();
		if (!tx || rule.category_id === null) return;
		try {
			const { apply, ...body } = rule;
			const created = await createRule(body, { apply: apply ? undefined : 'false' });
			ruleOpen = false;
			await oncreated(apply ? t('rules.created', { count: created.match_count }) : t('detail.ruleCreatedLater'));
		} catch (err) {
			onerror((err as Error).message);
		}
	}
</script>

{#if tx}
	<section>
		{#if !ruleOpen}
			<button class="secondary wide" type="button" onclick={openRule}>
				<Plus size={17} />
				{t('detail.createRule')}
			</button>
		{:else}
			<h3>{t('detail.newRule')}</h3>
			<form class="rule" onsubmit={submitRule}>
				<div class="rule-row">
					<div class="field">
						{t('rules.fieldLabel')}
						<Select options={ruleFieldOptions} bind:value={rule.field} label={t('rules.fieldLabel')} onchange={changeField} />
					</div>
					<div class="field">
						{t('rules.condition')}
						<Select options={ruleMatchOptions} bind:value={rule.match_type} label={t('rules.condition')} />
					</div>
				</div>
				<label>
					{t('rules.text')}
					<input bind:value={rule.pattern} required maxlength="255" placeholder={t('rules.textPlaceholder')} />
				</label>
				<span class="match" class:no={!ruleMatchesThis}>
					{#if ruleMatchesThis}<Check size={14} /> {t('detail.matchesThis')}{:else}<Info size={14} />
						{t('detail.notMatchesThis')}{/if}
				</span>
				<div class="field">
					{t('common.category')}
					<CategorySelect {categories} bind:value={rule.category_id} empty={t('categorySelect.choose')} />
				</div>
				<Switch bind:checked={rule.apply}>{t('detail.applyNow')}</Switch>
				<p class="hint">{t('detail.manualNeverOverwritten')}</p>
				<div class="actions">
					<button class="ghost" type="button" onclick={() => (ruleOpen = false)}>{t('common.cancel')}</button>
					<button type="submit" disabled={rule.category_id === null || !rule.pattern.trim()}>
						{t('rules.create')}
					</button>
				</div>
			</form>
		{/if}
	</section>
{/if}

<style>
	section {
		padding: 1rem 0;
	}
	:global(section) + section {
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
	.wide {
		width: 100%;
		display: inline-flex;
		justify-content: center;
		gap: 0.4rem;
	}
	.rule {
		display: grid;
		gap: 0.85rem;
	}
	.rule-row {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 0.75rem;
	}
	.rule :global(.select-trigger),
	.rule input {
		width: 100%;
	}
	.match {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		margin-top: -0.4rem;
		font-size: 0.8rem;
		font-weight: 550;
		color: var(--accent-strong);
	}
	.match.no {
		color: var(--warn);
	}
	.rule .hint {
		margin-top: -0.4rem;
	}
	.actions {
		display: flex;
		justify-content: flex-end;
		gap: 0.5rem;
	}
</style>
