<!--
	An own logo in its tile. Fills the element around it, which sets size and corner radius; how the
	image sits in the tile depends on its pixels, see logoLook.ts.
-->
<script lang="ts" module>
	import { logoLook, type LogoLook, PLAIN } from '#lib/payees/logoLook.ts';

	/** Longest side of the copy that is analysed */
	const SAMPLE_SIZE = 64;
	/** Looks by image URL; the oldest one is dropped when full */
	const MAX_CACHED = 200;
	// Not reactive on purpose: a component reads it once per URL and keeps what it measured itself
	// eslint-disable-next-line svelte/prefer-svelte-reactivity
	const cache = new Map<string, LogoLook>();

	/** The image has to be from the same origin or a data URL, else the canvas is tainted */
	function measure(image: HTMLImageElement): LogoLook {
		try {
			const scale = Math.min(1, SAMPLE_SIZE / Math.max(image.naturalWidth, image.naturalHeight));
			const canvas = document.createElement('canvas');
			canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
			canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
			const context = canvas.getContext('2d', { willReadFrequently: true });
			if (!context) return PLAIN;
			context.drawImage(image, 0, 0, canvas.width, canvas.height);
			return logoLook(context.getImageData(0, 0, canvas.width, canvas.height).data, canvas.width, canvas.height);
		} catch {
			return PLAIN;
		}
	}
</script>

<script lang="ts">
	let { src, alt = '', onerror }: { src: string; alt?: string; onerror?: () => void } = $props();

	let measured = $state<{ src: string; look: LogoLook } | null>(null);
	let look = $derived(measured?.src === src ? measured.look : cache.get(src));

	function analyse(image: HTMLImageElement) {
		let found = cache.get(src);
		if (!found) {
			found = measure(image);
			if (cache.size >= MAX_CACHED) cache.delete(cache.keys().next().value!);
			cache.set(src, found);
		}
		measured = { src, look: found };
	}
</script>

<span
	class="logo-tile {look?.mode ?? 'pending'}"
	class:dark={look?.mode === 'inset' && look.tile === 'dark'}
	style:background={look?.mode === 'fill' ? look.background : null}
>
	{#key src}
		<img
			{src}
			{alt}
			loading="lazy"
			style:object-fit={look?.mode === 'fill' ? look.fit : null}
			onload={(e) => analyse(e.currentTarget as HTMLImageElement)}
			{onerror}
		/>
	{/key}
</span>

<style>
	.logo-tile {
		position: relative;
		display: grid;
		place-items: center;
		width: 100%;
		height: 100%;
		overflow: hidden;
		border-radius: inherit;
		background: var(--surface-2);
	}
	/* The thin ring of the bundled logos, drawn above the image so that a filling one does not hide it */
	.logo-tile::after {
		content: '';
		position: absolute;
		inset: 0;
		border-radius: inherit;
		box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--text) 16%, transparent);
		pointer-events: none;
	}
	/* Website icons are drawn for light backgrounds, so the tile stays white in dark mode */
	.inset {
		background: #fff;
	}
	.inset::after {
		box-shadow: inset 0 0 0 1px rgb(15 23 42 / 0.14);
	}
	.dark {
		background: #1f2937;
	}
	.dark::after {
		box-shadow: inset 0 0 0 1px rgb(255 255 255 / 0.16);
	}
	img {
		width: 80%;
		height: 80%;
		object-fit: contain;
	}
	.fill img {
		width: 100%;
		height: 100%;
	}
	.pending img {
		opacity: 0;
	}
</style>
