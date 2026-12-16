<!--
	Header of a sub page: back link, title and optional subtitle.
	For pages that replace an inline section of another page (for example the order review under the import).
-->
<script lang="ts">
	import ArrowLeft from '@lucide/svelte/icons/arrow-left';

	let {
		title,
		backHref,
		backLabel,
		subtitle = ''
	}: {
		title: string;
		backHref: string;
		backLabel: string;
		subtitle?: string;
	} = $props();
</script>

<header class="sub-head">
	<a class="back" href={backHref}><ArrowLeft size={16} /> {backLabel}</a>
	<h1 class="break-anywhere">{title}</h1>
	{#if subtitle}<p class="muted">{subtitle}</p>{/if}
</header>

<style>
	.sub-head {
		margin-bottom: 1.25rem;
		min-width: 0;
	}
	.back {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		margin-bottom: 0.5rem;
		font-size: 0.9rem;
		font-weight: 600;
		text-decoration: none;
	}
	.back:hover {
		text-decoration: underline;
	}
	h1 {
		margin: 0;
	}
	p {
		margin: 0.35rem 0 0;
	}
</style>
