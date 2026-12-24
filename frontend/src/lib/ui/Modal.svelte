<!--
	Generic dialog: centered card over a dimmed backdrop (bottom sheet below 640 px).
	The dialog is attached to <body> so containers with layout containment cannot clip it.
	Focus moves into the dialog on open and returns to the previous element on close.
	Escape and a click on the backdrop call onclose, unless `closable` is false (e.g. while a job runs).
-->
<script lang="ts" module>
	// Number of open modals: the page scroll is released when the last one closes
	let locks = 0;
	let previousOverflow = '';
</script>

<script lang="ts">
	import type { Snippet } from 'svelte';
	import { t } from '#lib/i18n/index.svelte.ts';
	import X from '@lucide/svelte/icons/x';

	let {
		open,
		title,
		subtitle,
		width = '32.5rem',
		closable = true,
		backdropClose = true,
		onclose,
		children,
		footer
	}: {
		open: boolean;
		title: string;
		subtitle?: string;
		/** Maximum width of the dialog on wide screens (any CSS length) */
		width?: string;
		/** false blocks every way to close it (Escape, backdrop, close button) */
		closable?: boolean;
		/** false: a click on the backdrop does not close (forms with input the user might lose) */
		backdropClose?: boolean;
		onclose: () => void;
		children: Snippet;
		/** Action buttons, right-aligned */
		footer?: Snippet;
	} = $props();

	const uid = $props.id();
	let panel = $state<HTMLDivElement>();
	// A drag that starts inside the dialog and ends on the backdrop must not close it
	let downOnBackdrop = false;

	function portal(node: HTMLElement) {
		document.body.appendChild(node);
		return { destroy: () => node.remove() };
	}

	$effect(() => {
		if (!open || !panel) return;
		const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
		panel.focus();
		if (locks++ === 0) {
			previousOverflow = document.body.style.overflow;
			document.body.style.overflow = 'hidden';
		}
		return () => {
			if (--locks === 0) document.body.style.overflow = previousOverflow;
			if (opener?.isConnected) opener.focus();
		};
	});

	function onkeydown(e: KeyboardEvent) {
		if (!open || !panel) return;
		if (e.key === 'Escape') {
			// Already handled inside the dialog (e.g. by the calendar, which is gone by now)
			if (e.defaultPrevented) return;
			// A dropdown opened from the dialog closes first
			if (document.querySelector('body > .layer')) return;
			// Only the topmost dialog reacts
			const overlays = document.querySelectorAll('body > .modal-overlay');
			if (overlays[overlays.length - 1] !== panel.parentElement) return;
			if (closable) {
				e.preventDefault();
				onclose();
			}
		} else if (e.key === 'Tab') {
			// Keep Tab inside the dialog
			const items = [...panel.querySelectorAll<HTMLElement>('a[href], button, input, textarea, [tabindex]:not([tabindex="-1"])')].filter(
				(el) => !(el as HTMLButtonElement).disabled && el.offsetParent !== null
			);
			if (!items.length) return;
			const first = items[0];
			const last = items[items.length - 1];
			if (e.shiftKey && (document.activeElement === first || document.activeElement === panel)) {
				e.preventDefault();
				last.focus();
			} else if (!e.shiftKey && document.activeElement === last) {
				e.preventDefault();
				first.focus();
			}
		}
	}
</script>

<svelte:window {onkeydown} />

{#if open}
	<!-- Escape is handled on the window; the backdrop click is a mouse shortcut for the close button -->
	<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
	<div
		use:portal
		class="modal-overlay"
		onpointerdown={(e) => (downOnBackdrop = e.target === e.currentTarget)}
		onclick={(e) => {
			if (closable && backdropClose && downOnBackdrop && e.target === e.currentTarget) onclose();
		}}
	>
		<div
			bind:this={panel}
			class="dialog"
			style:--modal-width={width}
			role="dialog"
			aria-modal="true"
			aria-labelledby="{uid}-title"
			aria-describedby={subtitle ? `${uid}-sub` : undefined}
			tabindex="-1"
		>
			<header>
				<div class="titles">
					<h2 id="{uid}-title">{title}</h2>
					{#if subtitle}<p id="{uid}-sub" class="muted small">{subtitle}</p>{/if}
				</div>
				<button type="button" class="ghost icon close" aria-label={t('common.close')} disabled={!closable} onclick={onclose}>
					<X size={18} />
				</button>
			</header>
			<div class="body">{@render children()}</div>
			{#if footer}<footer>{@render footer()}</footer>{/if}
		</div>
	</div>
{/if}

<style>
	/* Below the dropdown layer (z-index 1000) so Select and DatePicker open on top of the dialog */
	.modal-overlay {
		position: fixed;
		inset: 0;
		z-index: 900;
		display: flex;
		align-items: center;
		justify-content: center;
		padding: 1rem;
		background: rgb(15 23 42 / 0.45);
		animation: fade 0.15s ease-out;
	}
	.dialog {
		display: flex;
		flex-direction: column;
		width: min(var(--modal-width), 100%);
		max-height: calc(100dvh - 2rem);
		background: var(--surface);
		color: var(--text);
		border: 1px solid var(--border);
		border-radius: 20px;
		box-shadow: var(--shadow-lg);
		overflow: hidden;
		animation: pop 0.16s ease-out;
	}
	.dialog:focus {
		outline: none;
	}
	header {
		display: flex;
		align-items: flex-start;
		gap: 0.75rem;
		padding: 1.15rem 1.25rem 0.75rem;
		flex: none;
	}
	.titles {
		flex: 1;
		min-width: 0;
	}
	h2 {
		margin: 0;
		font-size: 1.1rem;
		overflow-wrap: anywhere;
	}
	.titles p {
		margin: 0.2rem 0 0;
		overflow-wrap: anywhere;
	}
	.close {
		flex: none;
		margin: -0.25rem -0.4rem 0 0;
	}
	.body {
		flex: 1;
		min-height: 0;
		overflow-y: auto;
		overscroll-behavior: contain;
		padding: 0.25rem 1.25rem 1.25rem;
	}
	footer {
		display: flex;
		flex-wrap: wrap;
		justify-content: flex-end;
		align-items: center;
		gap: 0.5rem;
		padding: 0.85rem 1.25rem;
		border-top: 1px solid var(--border);
		flex: none;
	}
	/* Phones: bottom sheet that keeps a safe margin to the top edge */
	@media (max-width: 639px) {
		.modal-overlay {
			align-items: flex-end;
			padding: 2rem 0 0;
		}
		.dialog {
			width: 100%;
			max-height: 100%;
			border-radius: 20px 20px 0 0;
			border-bottom: 0;
			animation: slide 0.2s cubic-bezier(0.2, 0.9, 0.3, 1);
		}
		footer {
			padding-bottom: calc(0.85rem + env(safe-area-inset-bottom));
		}
		.body {
			padding-inline: 1rem;
		}
		header {
			padding-inline: 1rem;
		}
	}
	@keyframes fade {
		from {
			opacity: 0;
		}
	}
	@keyframes pop {
		from {
			opacity: 0;
			transform: scale(0.97) translateY(6px);
		}
	}
	@keyframes slide {
		from {
			transform: translateY(100%);
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.modal-overlay,
		.dialog {
			animation: none;
		}
	}
</style>
