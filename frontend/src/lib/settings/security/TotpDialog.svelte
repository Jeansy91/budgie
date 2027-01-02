<!--
	Two-factor sign-in: set up (password, QR code, recovery codes), new recovery
	codes (password, codes) and turning it off (password).
-->
<script lang="ts">
	import { tick } from 'svelte';
	import { disableTotp, enableTotp, renewRecoveryCodes, setupTotp } from '#lib/api.ts';
	import { copyText, groupSecret } from '#lib/auth/security.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import { Modal, PasswordInput } from '#lib/ui/index.ts';
	import RecoveryCodes from '#lib/settings/security/RecoveryCodes.svelte';
	import type { TotpSetup } from '#lib/types.ts';

	let {
		mode,
		onclose,
		onchanged
	}: {
		mode: 'setup' | 'renew' | 'disable';
		onclose: () => void;
		/** Something changed on the server; the message goes to the page */
		onchanged: (message?: string) => void;
	} = $props();

	const uid = $props.id();
	let password = $state('');
	let code = $state('');
	let setup = $state<TotpSetup | null>(null);
	let codes = $state<string[] | null>(null);
	let error = $state('');
	let copyState = $state('');
	let busy = $state(false);

	const title = $derived(
		codes ? t('security.recovery') : t(mode === 'setup' ? 'security.setupLabel' : mode === 'renew' ? 'security.renew' : 'security.turnOff')
	);

	/** After the dialog took the focus itself */
	const focus = (node: HTMLElement) => {
		tick().then(() => node.focus());
	};

	async function submit(e: SubmitEvent) {
		e.preventDefault();
		busy = true;
		error = '';
		try {
			if (mode === 'disable') {
				await disableTotp(password);
				onchanged(t('security.turnedOff'));
				onclose();
			} else if (mode === 'renew') {
				codes = (await renewRecoveryCodes(password)).recovery_codes;
				onchanged();
			} else if (!setup) {
				setup = await setupTotp(password);
				password = '';
			} else {
				codes = (await enableTotp(code)).recovery_codes;
				setup = null;
				onchanged(t('security.turnedOn'));
			}
		} catch (err) {
			error = (err as Error).message;
		}
		busy = false;
	}

	async function copySecret(secret: string) {
		copyState = t((await copyText(secret)) ? 'security.copied' : 'security.copyFailed');
	}
</script>

<Modal open {title} closable={!codes && !busy} backdropClose={false} {onclose}>
	{#if codes}
		<RecoveryCodes {codes} />
	{:else}
		<form id="{uid}-form" class="fields" onsubmit={submit}>
			{#if setup}
				<p>{t('security.scanIntro')}</p>
				<img class="qr" src={setup.qr_svg} alt={t('security.qrAlt')} />
				<div class="secret">
					<span class="muted small">{t('security.secretLabel')}</span>
					<code>{groupSecret(setup.secret)}</code>
					<button type="button" class="link" onclick={() => copySecret(setup!.secret)}>{t('security.copySecret')}</button>
					<span class="muted small" role="status">{copyState}</span>
				</div>
				<label>
					{t('auth.code')}
					<input bind:value={code} inputmode="numeric" autocomplete="one-time-code" required {@attach focus} />
				</label>
			{:else}
				<p>
					{mode === 'disable' ? t('security.turnOffText') : mode === 'renew' ? t('security.renewText') : t('security.passwordIntro')}
				</p>
				<label>
					{t('settings.currentPassword')}
					<PasswordInput bind:value={password} required autocomplete="current-password" {@attach focus} />
				</label>
			{/if}
			{#if error}<div class="error" role="alert">{error}</div>{/if}
		</form>
	{/if}
	{#snippet footer()}
		{#if codes}
			<button type="button" onclick={onclose}>{t('security.saved')}</button>
		{:else}
			<button type="button" class="secondary" disabled={busy} onclick={onclose}>{t('common.cancel')}</button>
			<button type="submit" form="{uid}-form" disabled={busy}>
				{#if mode === 'disable'}
					{t('security.turnOffConfirm')}
				{:else if mode === 'renew'}
					{t('security.renew')}
				{:else}
					{t(setup ? 'security.enable' : 'security.next')}
				{/if}
			</button>
		{/if}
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
	.qr {
		align-self: center;
		width: min(13rem, 100%);
		aspect-ratio: 1;
		padding: 0.75rem;
		background: #fff;
		border-radius: var(--radius-sm);
	}
	.secret {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 0.15rem;
		text-align: center;
	}
	code {
		font-size: 1rem;
		overflow-wrap: anywhere;
		user-select: all;
	}
	.secret button {
		min-height: 2.75rem;
	}
	.secret [role='status']:empty {
		display: none;
	}
</style>
