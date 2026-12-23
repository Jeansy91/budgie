<!--
	A sub-setting below a settings entry. With onclick the whole row is a button
	that opens its details (current value and a chevron); otherwise children is
	the control at the right edge.
-->
<script lang="ts">
	import type { Snippet } from 'svelte';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';

	let {
		label,
		value = '',
		muted = false,
		onclick,
		children
	}: {
		label: string;
		value?: string;
		/** The setting above is switched off */
		muted?: boolean;
		onclick?: () => void;
		children?: Snippet;
	} = $props();
</script>

{#if onclick}
	<button type="button" class="row" class:muted {onclick}>
		<span class="body">
			<span class="label">{label}</span>
			<span class="end value" title={value}>{value}</span>
		</span>
		<span class="chevron" aria-hidden="true"><ChevronRight size={17} /></span>
	</button>
{:else}
	<div class="row" class:muted>
		<span class="body">
			<span class="label">{label}</span>
			<span class="end">{@render children?.()}</span>
		</span>
	</div>
{/if}

<style>
	.row {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		width: 100%;
		min-height: 2.75rem;
		padding: 0.35rem 0.75rem 0.35rem 0.9rem;
		font-size: 0.9rem;
		text-align: left;
	}
	button.row {
		border-radius: 0;
		background: transparent;
		color: var(--text);
		box-shadow: none;
		font-weight: inherit;
	}
	button.row:hover {
		background: var(--surface-3);
		box-shadow: none;
		filter: none;
		transform: none;
	}
	button.row:focus-visible {
		/* Inside the row: the surrounding box clips an outer ring */
		outline: 2px solid var(--accent);
		outline-offset: -2px;
		box-shadow: none;
	}
	.body {
		flex: 1;
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.15rem 0.75rem;
		min-width: 0;
	}
	.label {
		margin-right: auto;
		font-weight: 550;
	}
	.end {
		max-width: 100%;
	}
	.value {
		min-width: 0;
		overflow: hidden;
		white-space: nowrap;
		text-overflow: ellipsis;
		color: var(--muted);
	}
	.chevron {
		display: flex;
		flex: none;
		color: var(--muted);
	}
	.muted .label {
		color: var(--muted);
		font-weight: 450;
	}
</style>
