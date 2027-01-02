<!-- New recovery codes, shown only once: copy them or save them as a file. -->
<script lang="ts">
	import { tick } from 'svelte';
	import { copyText } from '#lib/auth/security.ts';
	import { t } from '#lib/i18n/index.svelte.ts';

	let { codes }: { codes: string[] } = $props();
	let copyState = $state('');

	const focus = (node: HTMLElement) => {
		tick().then(() => node.focus());
	};
	const text = () => codes.join('\n') + '\n';

	async function copy() {
		copyState = t((await copyText(text())) ? 'security.copied' : 'security.copyFailed');
	}

	function download() {
		const url = URL.createObjectURL(new Blob([`${t('security.fileTitle')}\n\n${text()}`], { type: 'text/plain' }));
		const link = document.createElement('a');
		link.href = url;
		link.download = t('security.fileName');
		link.click();
		// Some browsers read the blob only after the click returned
		setTimeout(() => URL.revokeObjectURL(url), 1000);
	}
</script>

<p>{t('security.codesIntro')}</p>
<ul aria-label={t('security.recovery')}>
	{#each codes as code (code)}
		<li><code>{code}</code></li>
	{/each}
</ul>
<div class="actions">
	<button type="button" class="secondary" onclick={copy} {@attach focus}>{t('security.copy')}</button>
	<button type="button" class="secondary" onclick={download}>{t('security.download')}</button>
</div>
<p class="muted small status" role="status">{copyState}</p>

<style>
	p {
		margin: 0 0 0.85rem;
	}
	ul {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(8.5rem, 1fr));
		gap: 0.4rem 1rem;
		list-style: none;
		margin: 0 0 0.85rem;
		padding: 0.85rem 1rem;
		background: var(--surface-2);
		border-radius: var(--radius-sm);
		text-align: center;
	}
	code {
		font-size: 0.95rem;
		overflow-wrap: anywhere;
		user-select: all;
	}
	.actions {
		display: flex;
		flex-wrap: wrap;
		justify-content: center;
		gap: 0.5rem;
	}
	.actions button {
		min-height: 2.75rem;
	}
	.status {
		margin: 0.5rem 0 0;
		text-align: center;
	}
	.status:empty {
		display: none;
	}
</style>
