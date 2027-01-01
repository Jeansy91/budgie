<!--
	Sub navigation of an area: links in a segmented bar. The entry whose path is the
	current one is active (a query string does not matter), unless an entry says so itself. The bar scrolls within itself when the labels do not fit.
-->
<script lang="ts">
	import { page } from '$app/state';
	import { intlLocale } from '#lib/i18n/index.svelte.ts';

	let {
		label,
		items,
		small = false
	}: {
		/** Accessible name of the navigation */
		label: string;
		/** `active` marks an entry as current also on pages below its path */
		items: { href: string; label: string; count?: number; active?: boolean }[];
		/** A smaller bar for the views within a tab */
		small?: boolean;
	} = $props();
</script>

<nav class="tabs" class:small aria-label={label}>
	{#each items as item (item.href)}
		{@const here = page.url.pathname === item.href.split('?')[0]}
		{@const active = item.active ?? here}
		<a href={item.href} class:active aria-current={here ? 'page' : active ? 'true' : undefined}>
			{item.label}
			{#if item.count}<span class="count">{item.count.toLocaleString(intlLocale())}</span>{/if}
		</a>
	{/each}
</nav>

<style>
	.tabs {
		display: flex;
		gap: 0.25rem;
		width: fit-content;
		max-width: 100%;
		overflow-x: auto;
		margin-bottom: 1.5rem;
		padding: 0.25rem;
		background: var(--surface-3);
		border-radius: var(--radius-sm);
		scrollbar-width: none;
	}
	a {
		flex: none;
		display: inline-flex;
		align-items: center;
		justify-content: center;
		gap: 0.45rem;
		min-height: 2.5rem;
		padding: 0 1rem;
		border-radius: 9px;
		color: var(--muted);
		font-size: 0.92rem;
		font-weight: 600;
		text-decoration: none;
		white-space: nowrap;
	}
	a:hover {
		color: var(--text);
	}
	a.active {
		background: var(--surface);
		color: var(--accent-strong);
		box-shadow:
			0 1px 2px rgb(15 23 42 / 0.08),
			0 2px 8px rgb(15 23 42 / 0.06);
	}
	/* Inside the bar: an outer ring would be cut off by the scroll container */
	a:focus-visible {
		box-shadow: inset 0 0 0 2px var(--accent);
	}
	.count {
		min-width: 1.35rem;
		padding: 0.05rem 0.45rem;
		border-radius: 999px;
		background: var(--warn-soft);
		color: var(--warn);
		font-size: 0.72rem;
		line-height: 1.4;
		text-align: center;
		font-variant-numeric: tabular-nums;
	}
	.small {
		margin-top: -0.75rem;
		padding: 0.2rem;
	}
	.small a {
		min-height: 2.1rem;
		font-size: 0.85rem;
	}
	@media (max-width: 480px) {
		a {
			padding: 0 0.75rem;
		}
	}
</style>
