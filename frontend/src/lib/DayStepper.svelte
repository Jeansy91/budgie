<!--
	−/+ control for the number of days at the end of a month (salary shift).
	class="large" gives touch-sized buttons.
-->
<script lang="ts">
	import { t } from '#lib/i18n/index.svelte.ts';
	import Minus from '@lucide/svelte/icons/minus';
	import Plus from '@lucide/svelte/icons/plus';

	let {
		value,
		onchange,
		disabled = false,
		class: cls = ''
	}: { value: number; onchange: (days: number) => void; disabled?: boolean; class?: string } = $props();

	// Limits of the API
	const MIN = 1;
	const MAX = 15;
</script>

<div class="stepper {cls}" class:off={disabled}>
	<button type="button" aria-label={t('budget.fewerDays')} onclick={() => onchange(value - 1)} disabled={disabled || value <= MIN}>
		<Minus size={15} />
	</button>
	<span class="val" aria-live="polite"><strong>{value}</strong> {t('budget.days', { count: value })}</span>
	<button type="button" aria-label={t('budget.moreDays')} onclick={() => onchange(value + 1)} disabled={disabled || value >= MAX}>
		<Plus size={15} />
	</button>
</div>

<style>
	.stepper {
		display: inline-flex;
		align-items: center;
		gap: 0.25rem;
		padding: 0.2rem;
		border-radius: 999px;
		background: var(--surface-2);
		flex: none;
	}
	button {
		display: grid;
		place-items: center;
		width: 2rem;
		height: 2rem;
		padding: 0;
		border-radius: 999px;
		background: var(--surface);
		color: var(--text);
		box-shadow: var(--shadow);
	}
	.large button {
		width: 2.75rem;
		height: 2.75rem;
	}
	.val {
		min-width: 4.6rem;
		text-align: center;
		font-size: 0.9rem;
		color: var(--muted);
	}
	.off .val strong {
		color: var(--muted);
	}
	.val strong {
		color: var(--text);
		font-variant-numeric: tabular-nums;
	}
</style>
