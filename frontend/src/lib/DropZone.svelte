<!--
	Drop target with a file input on top, so it also works with a click and the keyboard.
-->
<script lang="ts">
	import Upload from '@lucide/svelte/icons/upload';

	let {
		title,
		hint,
		accept,
		multiple = false,
		busy = false,
		onfiles
	}: {
		title: string;
		hint: string;
		accept: string;
		multiple?: boolean;
		busy?: boolean;
		onfiles: (files: File[]) => void;
	} = $props();

	let dragging = $state(false);

	function pick(input: HTMLInputElement) {
		const files = [...(input.files ?? [])];
		// Allows choosing the same file again
		input.value = '';
		if (files.length) onfiles(files);
	}
</script>

<label
	class="drop"
	class:dragging
	class:busy
	ondragover={(e) => {
		e.preventDefault();
		dragging = true;
	}}
	ondragleave={() => (dragging = false)}
	ondrop={(e) => {
		e.preventDefault();
		dragging = false;
		const files = [...(e.dataTransfer?.files ?? [])];
		if (!busy && files.length) onfiles(multiple ? files : files.slice(0, 1));
	}}
>
	<span class="icon"><Upload size={22} /></span>
	<strong>{title}</strong>
	<span class="muted small">{hint}</span>
	<input type="file" {accept} {multiple} disabled={busy} onchange={(e) => pick(e.currentTarget)} />
</label>

<style>
	.drop {
		position: relative;
		display: flex;
		flex-direction: column;
		align-items: center;
		text-align: center;
		gap: 0.35rem;
		padding: 1.5rem 1rem;
		border: 2px dashed var(--border);
		border-radius: var(--radius);
		background: var(--surface);
		color: var(--text);
		font-size: 0.95rem;
		cursor: pointer;
		transition:
			border-color 0.15s,
			background 0.15s;
	}
	.drop:hover,
	.drop.dragging {
		border-color: var(--accent);
		background: color-mix(in srgb, var(--accent-soft) 50%, var(--surface));
	}
	.drop:focus-within {
		box-shadow: var(--ring);
	}
	.drop.busy {
		opacity: 0.7;
	}
	.drop input {
		position: absolute;
		inset: 0;
		width: 100%;
		opacity: 0;
		cursor: pointer;
	}
	.icon {
		display: grid;
		place-items: center;
		width: 3rem;
		height: 3rem;
		border-radius: 16px;
		background: var(--gradient);
		color: #fff;
		margin-bottom: 0.3rem;
	}
</style>
