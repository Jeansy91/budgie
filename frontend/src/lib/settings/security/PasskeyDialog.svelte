<!-- Adds a passkey: password and name, then the dialog of the browser. -->
<script lang="ts">
	import { tick } from 'svelte';
	import { addPasskey, getPasskeyOptions } from '#lib/api.ts';
	import { platformName } from '#lib/auth/security.ts';
	import { PasskeyError, createPasskey } from '#lib/auth/webauthn.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import { Modal, PasswordInput } from '#lib/ui/index.ts';

	let { onclose, onchanged }: { onclose: () => void; onchanged: (message: string) => void } = $props();

	const uid = $props.id();
	let password = $state('');
	let name = $state(platformName(navigator.userAgent));
	let error = $state('');
	/** Cancelling is no error */
	let hint = $state('');
	let busy = $state(false);

	const focus = (node: HTMLElement) => {
		tick().then(() => node.focus());
	};

	async function submit(e: SubmitEvent) {
		e.preventDefault();
		busy = true;
		error = '';
		hint = '';
		try {
			const credential = await createPasskey(await getPasskeyOptions(password));
			await addPasskey(name.trim(), credential);
			onchanged(t('security.passkeyAdded'));
			onclose();
		} catch (err) {
			if (err instanceof PasskeyError && err.kind === 'cancelled') hint = err.message;
			else error = (err as Error).message;
		}
		busy = false;
	}
</script>

<Modal open title={t('security.addPasskey')} closable={!busy} backdropClose={false} {onclose}>
	<form id="{uid}-form" class="fields" onsubmit={submit}>
		<label>
			{t('settings.currentPassword')}
			<PasswordInput bind:value={password} required autocomplete="current-password" {@attach focus} />
		</label>
		<label>{t('security.passkeyName')} <input bind:value={name} required pattern=".*\S.*" maxlength="100" /></label>
		<p class="muted small" role="status">{hint}</p>
		{#if error}<div class="error" role="alert">{error}</div>{/if}
	</form>
	{#snippet footer()}
		<button type="button" class="secondary" disabled={busy} onclick={onclose}>{t('common.cancel')}</button>
		<button type="submit" form="{uid}-form" disabled={busy}>{t('common.add')}</button>
	{/snippet}
</Modal>

<style>
	.fields {
		display: flex;
		flex-direction: column;
		gap: 0.85rem;
	}
	p,
	.error {
		margin: 0;
	}
	p:empty {
		display: none;
	}
</style>
