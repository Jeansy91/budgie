<!--
	Dialog to set the household's own logo for a payee: fetched from a website by the Budgie server
	or uploaded, and the words a payee name must contain for it.
-->
<script lang="ts">
	import { onDestroy, untrack } from 'svelte';
	import Check from '@lucide/svelte/icons/check';
	import Info from '@lucide/svelte/icons/info';
	import Upload from '@lucide/svelte/icons/upload';
	import { deletePayeeLogo, fetchPayeeLogo, savePayeeLogo } from '#lib/api.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import { LogoImageError, toLogoPng } from '#lib/payees/logoImage.ts';
	import PayeeAvatar from '#lib/payees/PayeeAvatar.svelte';
	import { checkPattern, initialPattern, matchLogo } from '#lib/payees/payeeLogos.ts';
	import { payeeLogos, reloadPayeeLogos } from '#lib/payees/payeeLogos.svelte.ts';
	import type { Transaction } from '#lib/types.ts';
	import { Modal } from '#lib/ui/index.ts';

	let {
		tx,
		onclose
	}: {
		tx: Pick<Transaction, 'custom_name' | 'linked_merchant' | 'payee' | 'booking_text' | 'purpose'>;
		onclose: () => void;
	} = $props();

	let current = $derived(matchLogo(tx, payeeLogos.list));
	// Prefilled once: a reload of the list must not overwrite what the user typed
	let pattern = $state(untrack(() => initialPattern(tx, payeeLogos.list)));
	let website = $state(untrack(() => matchLogo(tx, payeeLogos.list)?.source_host ?? ''));
	let check = $derived(checkPattern(tx, pattern, payeeLogos.list));

	/** The new image, not saved yet */
	let picked = $state<{ file: Blob; url: string; host: string | null } | null>(null);
	let busy = $state<'fetch' | 'read' | 'save' | null>(null);
	let error = $state('');
	let alive = true;

	/** Converts the image in the browser; what is previewed is what gets saved */
	async function pick(source: Blob, host: string | null) {
		const file = await toLogoPng(source);
		if (!alive) return;
		if (picked) URL.revokeObjectURL(picked.url);
		picked = { file, url: URL.createObjectURL(file), host };
	}

	onDestroy(() => {
		alive = false;
		if (picked) URL.revokeObjectURL(picked.url);
	});

	async function run(kind: 'fetch' | 'read' | 'save', action: () => Promise<void>) {
		busy = kind;
		error = '';
		try {
			await action();
		} catch (e) {
			error = e instanceof LogoImageError ? t(`payeeLogo.${e.reason}`) : (e as Error).message;
		} finally {
			busy = null;
		}
	}

	function fetchLogo(e: SubmitEvent) {
		e.preventDefault();
		if (busy || !website.trim()) return;
		void run('fetch', async () => {
			const found = await fetchPayeeLogo(website.trim());
			const bytes = Uint8Array.from(atob(found.image), (c) => c.charCodeAt(0));
			await pick(new Blob([bytes], { type: found.media_type }), found.source_host);
		});
	}

	function upload(input: HTMLInputElement) {
		const file = input.files?.[0];
		input.value = ''; // the same file can be chosen again
		if (file) void run('read', () => pick(file, null));
	}

	function save() {
		const image = picked;
		if (!image || !check.valid) return;
		void run('save', async () => {
			await savePayeeLogo(pattern, image.file, image.host);
			await reloadPayeeLogos();
			onclose();
		});
	}

	function remove() {
		const logo = current;
		if (!logo) return;
		void run('save', async () => {
			await deletePayeeLogo(logo.id);
			await reloadPayeeLogos();
			onclose();
		});
	}
</script>

<Modal open title={t('payeeLogo.title')} subtitle={t('payeeLogo.household')} width="28rem" backdropClose={false} {onclose}>
	<div class="content">
		<div class="preview">
			{#if picked}
				<span class="tile"><img src={picked.url} alt={t('payeeLogo.preview')} /></span>
				<span class="muted small">{t('payeeLogo.unsaved')}</span>
			{:else}
				<span class="shown"><PayeeAvatar {tx} large /></span>
			{/if}
		</div>

		{#if error}<div class="error" role="alert">{error}</div>{/if}

		<form onsubmit={fetchLogo}>
			<label for="logo-website">{t('payeeLogo.website')}</label>
			<div class="fetch">
				<input
					id="logo-website"
					type="text"
					inputmode="url"
					maxlength="2000"
					autocomplete="off"
					autocapitalize="off"
					spellcheck="false"
					placeholder={t('payeeLogo.websitePlaceholder')}
					bind:value={website}
				/>
				<button type="submit" class="secondary" disabled={busy !== null || !website.trim()}>
					{busy === 'fetch' ? t('payeeLogo.fetching') : t('payeeLogo.fetch')}
				</button>
			</div>
			<p class="muted hint">{t('payeeLogo.fetchHint')}</p>
		</form>

		<label class="upload">
			<Upload size={16} />
			<span>{t('payeeLogo.upload')}</span>
			<input
				type="file"
				accept="image/png,image/jpeg,image/webp,image/gif,image/x-icon,image/svg+xml,.ico,.svg"
				disabled={busy !== null}
				onchange={(e) => upload(e.currentTarget)}
			/>
		</label>

		<div>
			<label for="logo-pattern">{t('payeeLogo.pattern')}</label>
			<input id="logo-pattern" type="text" maxlength="200" autocomplete="off" spellcheck="false" bind:value={pattern} />
			<p class="hint match" class:no={!check.matches || check.shadowedBy !== null} aria-live="polite">
				{#if !check.valid}
					<Info size={14} /> {t('payeeLogo.tooShort')}
				{:else if !check.matches}
					<Info size={14} /> {t('payeeLogo.noMatch')}
				{:else if check.shadowedBy !== null}
					<Info size={14} /> {t('payeeLogo.shadowed', { pattern: check.shadowedBy })}
				{:else}
					<Check size={14} /> {t('payeeLogo.match')}
				{/if}
			</p>
		</div>
	</div>

	{#snippet footer()}
		{#if current}
			<button type="button" class="danger remove" disabled={busy !== null} onclick={remove}>{t('payeeLogo.remove')}</button>
		{/if}
		<button type="button" class="ghost" onclick={onclose}>{t('common.cancel')}</button>
		<button type="button" disabled={busy !== null || !picked || !check.valid} onclick={save}>
			{busy === 'save' ? t('common.saving') : t('common.save')}
		</button>
	{/snippet}
</Modal>

<style>
	.content {
		display: flex;
		flex-direction: column;
		gap: 1rem;
	}
	.preview {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 0.35rem;
	}
	/* The same look as in PayeeAvatar, bigger */
	.tile {
		display: grid;
		place-items: center;
		width: 4.5rem;
		height: 4.5rem;
		border-radius: 20px;
		background: #fff;
		box-shadow: inset 0 0 0 1px rgb(15 23 42 / 0.16);
	}
	.tile img {
		width: 80%;
		height: 80%;
		object-fit: contain;
	}
	.shown {
		display: flex;
		margin: 0.875rem;
		transform: scale(1.64);
	}
	.error {
		margin: 0;
	}
	label {
		margin-bottom: 0.35rem;
	}
	input:not([type='file']) {
		width: 100%;
	}
	.fetch {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem;
	}
	.fetch input {
		flex: 1 1 12rem;
		width: auto;
		min-width: 0;
	}
	.hint {
		margin: 0.35rem 0 0;
		font-size: 0.8rem;
	}
	.match {
		display: flex;
		align-items: center;
		gap: 0.3rem;
		color: var(--accent-strong);
		overflow-wrap: anywhere;
	}
	.match :global(svg) {
		flex: none;
	}
	.match.no {
		color: var(--warn);
	}
	/* File input styled as a button; the real input stays focusable */
	.upload {
		position: relative;
		align-self: flex-start;
		flex-direction: row;
		align-items: center;
		gap: 0.45rem;
		margin: 0;
		padding: 0.55rem 1.1rem;
		border-radius: 999px;
		background: var(--surface-2);
		color: var(--text);
		font-size: 0.9rem;
		font-weight: 600;
		cursor: pointer;
	}
	.upload:hover {
		background: var(--surface-3);
	}
	.upload:focus-within {
		box-shadow: var(--ring);
	}
	.upload input {
		position: absolute;
		inset: 0;
		width: 100%;
		opacity: 0;
		cursor: pointer;
	}
	.remove {
		margin-right: auto;
	}
</style>
