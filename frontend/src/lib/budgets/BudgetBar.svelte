<!-- How much of a budget is used. Decorative: the text next to it says the same. -->
<script lang="ts">
	import type { Progress } from '#lib/budgets/budgets.ts';

	let { state }: { state: Progress } = $props();
</script>

<span class="bar" class:over={state.over} aria-hidden="true"><span style:width="{state.pct}%"></span></span>

<style>
	.bar {
		display: block;
		height: 8px;
		border-radius: 99px;
		background: var(--surface-3);
		overflow: hidden;
	}
	.bar span {
		display: block;
		height: 100%;
		border-radius: 99px;
		background: var(--accent);
	}
	.over span {
		background: var(--expense);
	}
</style>
