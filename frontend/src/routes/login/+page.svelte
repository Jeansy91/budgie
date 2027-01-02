<script lang="ts">
	import { PasswordInput } from '#lib/ui/index.ts';
	import { goto, invalidateAll } from '$app/navigation';
	import { ApiError, getPasskeyLoginOptions, getSetupStatus, login, loginSecondFactor, loginWithPasskey } from '#lib/api.ts';
	import { PasskeyError, getPasskey, passkeysSupported } from '#lib/auth/webauthn.ts';
	import Logo from '#lib/Logo.svelte';
	import LanguageSwitch from '#lib/LanguageSwitch.svelte';
	import { t } from '#lib/i18n/index.svelte.ts';
	import KeyRound from '@lucide/svelte/icons/key-round';

	let username = $state('');
	let password = $state('');
	let code = $state('');
	let step = $state<'password' | 'code'>('password');
	let recovery = $state(false);
	let error = $state('');
	/** Cancelling the browser dialog is no error */
	let hint = $state('');
	let busy = $state(false);

	let passkeyLogin = $state(false);
	if (passkeysSupported()) {
		getSetupStatus()
			.then((s) => (passkeyLogin = s.passkey_login))
			.catch(() => {});
	}

	const focus = (node: HTMLElement) => node.focus();

	async function run(action: () => Promise<void>) {
		busy = true;
		error = '';
		hint = '';
		try {
			await action();
		} catch (err) {
			if (err instanceof PasskeyError && err.kind === 'cancelled') hint = err.message;
			else error = (err as Error).message;
			if (err instanceof ApiError && err.code === 'login_expired') toPassword();
		} finally {
			busy = false;
		}
	}

	async function enter() {
		await invalidateAll();
		await goto('/');
	}

	function toPassword() {
		step = 'password';
		code = '';
		recovery = false;
	}

	function submitPassword(e: SubmitEvent) {
		e.preventDefault();
		run(async () => {
			const result = await login(username, password);
			if (!result.second_factor_required) return enter();
			password = '';
			step = 'code';
		});
	}

	function submitCode(e: SubmitEvent) {
		e.preventDefault();
		run(async () => {
			await loginSecondFactor(code);
			await enter();
		});
	}

	function signInWithPasskey() {
		run(async () => {
			await loginWithPasskey(await getPasskey(await getPasskeyLoginOptions()));
			await enter();
		});
	}

	function switchCode() {
		recovery = !recovery;
		code = '';
		error = '';
	}
</script>

<div class="auth-wrap">
	<div class="auth card">
		<LanguageSwitch />
		<div class="logo"><Logo size={52} /></div>
		{#if step === 'password'}
			<h1>{t('auth.welcomeBack')}</h1>
			<p class="muted">{t('auth.loginIntro')}</p>
		{:else}
			<h1>{t('auth.secondFactorTitle')}</h1>
			<p class="muted">{t(recovery ? 'auth.recoveryIntro' : 'auth.codeIntro')}</p>
		{/if}
		{#if error}<div class="error" role="alert">{error}</div>{/if}
		{#if step === 'password'}
			<form onsubmit={submitPassword}>
				<label>{t('auth.username')} <input bind:value={username} autocomplete="username" required /></label>
				<label>{t('auth.password')} <PasswordInput bind:value={password} autocomplete="current-password" required /></label>
				<button disabled={busy}>{t('auth.login')}</button>
			</form>
			{#if passkeyLogin}
				<div class="divider">{t('auth.or')}</div>
				<button type="button" class="secondary passkey" disabled={busy} onclick={signInWithPasskey}>
					<KeyRound size={17} />
					{t('auth.passkeyLogin')}
				</button>
			{/if}
			<p class="muted small hint" role="status">{hint}</p>
		{:else}
			<form onsubmit={submitCode}>
				{#key recovery}
					<label>
						{t(recovery ? 'auth.recoveryCode' : 'auth.code')}
						<input
							bind:value={code}
							inputmode={recovery ? 'text' : 'numeric'}
							autocomplete={recovery ? 'off' : 'one-time-code'}
							autocapitalize="none"
							spellcheck="false"
							required
							{@attach focus}
						/>
					</label>
				{/key}
				<button disabled={busy}>{t('auth.confirm')}</button>
			</form>
			<div class="links">
				<button type="button" class="link" onclick={switchCode}>{t(recovery ? 'auth.useCode' : 'auth.useRecovery')}</button>
				<button
					type="button"
					class="link"
					disabled={busy}
					onclick={() => {
						toPassword();
						error = '';
					}}
				>
					{t('auth.back')}
				</button>
			</div>
		{/if}
	</div>
</div>

<style>
	.auth-wrap {
		min-height: 100vh;
		display: grid;
		place-items: center;
		padding: 1.5rem;
		background:
			radial-gradient(circle at 15% 10%, rgb(16 185 129 / 0.25), transparent 45%),
			radial-gradient(circle at 85% 90%, rgb(14 165 233 / 0.22), transparent 45%), var(--bg);
	}
	.auth {
		width: 100%;
		max-width: 420px;
		padding: 2.25rem 2rem;
		box-shadow: var(--shadow-lg);
		text-align: center;
	}
	.logo {
		display: flex;
		justify-content: center;
		margin-bottom: 1rem;
	}
	h1 {
		margin-bottom: 0.4rem;
	}
	p {
		margin: 0 0 1.5rem;
	}
	form {
		display: grid;
		gap: 0.9rem;
		text-align: left;
	}
	form button {
		margin-top: 0.5rem;
		padding: 0.8rem;
	}
	.divider {
		display: flex;
		align-items: center;
		gap: 0.75rem;
		margin: 1.1rem 0;
		color: var(--muted);
		font-size: 0.85rem;
	}
	.divider::before,
	.divider::after {
		content: '';
		flex: 1;
		border-top: 1px solid var(--border);
	}
	.passkey {
		width: 100%;
		padding: 0.8rem;
	}
	.hint {
		margin: 0.75rem 0 0;
	}
	.hint:empty {
		display: none;
	}
	.links {
		display: flex;
		flex-direction: column;
		align-items: center;
		margin-top: 0.75rem;
	}
	.links button {
		min-height: 2.75rem;
	}
</style>
