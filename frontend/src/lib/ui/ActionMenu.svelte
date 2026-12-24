<!--
	"More actions" menu in a Popover (bottom sheet on phones).
	Open while `anchor` is set: the focus moves into the menu, arrows move between the entries,
	Escape and Tab return to the anchor. Selecting an entry focuses the anchor before it runs,
	so a dialog opened by the entry hands the focus back to it.
-->
<script lang="ts" module>
	export interface MenuItem {
		label: string;
		danger?: boolean;
		disabled?: boolean;
		onselect: () => void;
	}
</script>

<script lang="ts">
	import Popover from '#lib/ui/Popover.svelte';

	let {
		anchor,
		items,
		label,
		onclose
	}: {
		/** The button the menu belongs to; null = closed */
		anchor: HTMLElement | null;
		items: MenuItem[];
		/** Name of the menu and heading of the bottom sheet on mobile */
		label: string;
		onclose: () => void;
	} = $props();

	let menu = $state<HTMLDivElement>();

	const entries = () => [...(menu?.querySelectorAll<HTMLButtonElement>('button:not(:disabled)') ?? [])];

	$effect(() => {
		if (anchor) requestAnimationFrame(() => entries()[0]?.focus());
	});

	function dismiss() {
		anchor?.focus();
		onclose();
	}

	function onkeydown(e: KeyboardEvent) {
		if (e.key === 'Escape') {
			e.preventDefault();
			dismiss();
		} else if (e.key === 'Tab') {
			// The menu is attached to <body>: continue tabbing from the anchor
			dismiss();
		} else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
			e.preventDefault();
			const list = entries();
			const i = list.indexOf(document.activeElement as HTMLButtonElement);
			list[(i + (e.key === 'ArrowDown' ? 1 : -1) + list.length) % list.length]?.focus();
		}
	}

	function select(item: MenuItem) {
		dismiss();
		item.onselect();
	}
</script>

<Popover bind:open={() => anchor !== null, (v) => !v && onclose()} anchor={anchor ?? undefined} matchWidth={false} minWidth={230} {label}>
	<div class="menu" role="menu" tabindex="-1" aria-label={label} bind:this={menu} {onkeydown}>
		{#each items as item (item.label)}
			<button
				type="button"
				role="menuitem"
				class="ghost"
				class:danger-item={item.danger}
				disabled={item.disabled}
				onclick={() => select(item)}
			>
				{item.label}
			</button>
		{/each}
	</div>
</Popover>

<style>
	.menu {
		display: flex;
		flex-direction: column;
		padding: 0.3rem;
	}
	.menu:focus {
		outline: none;
	}
	.menu button {
		justify-content: flex-start;
		width: 100%;
		padding: 0.6rem 0.75rem;
		border-radius: 10px;
		color: var(--text);
		font-weight: 500;
		text-align: left;
	}
	.menu button.danger-item {
		color: var(--expense);
	}
	.menu button.danger-item:hover {
		background: var(--expense-soft);
		color: var(--expense);
	}
</style>
