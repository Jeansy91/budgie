<script lang="ts">
	import { api } from '#lib/api.ts';
	import { PageHeader, PasswordInput, RadioGroup } from '#lib/ui/index.ts';
	import { invalidateAll } from '$app/navigation';
	import { LOCALES, browserLocale, t, type Locale } from '#lib/i18n/index.svelte.ts';
	import Languages from '@lucide/svelte/icons/languages';

	let { data } = $props();
	let error = $state('');
	let notice = $state('');
	let pw = $state({ current_password: '', new_password: '' });

	// Language (per user; "auto" follows the browser)
	let language = $derived<Locale | 'auto'>(data.me?.language ?? 'auto');
	let languageOptions = $derived([
		{ value: 'auto' as const, label: t('settings.languageAuto') },
		...LOCALES.map((l) => ({ value: l.code, label: l.label }))
	]);
	const browserLanguage = LOCALES.find((l) => l.code === browserLocale())!.label;
	async function setLanguage(value: Locale | 'auto') {
		const preference = value === 'auto' ? null : value;
		try {
			await api('/auth/me', { method: 'PATCH', body: { language: preference } });
			// The layout load applies the new preference (see +layout.ts)
			await invalidateAll();
		} catch (e) {
			error = (e as Error).message;
		}
	}

	async function changePassword(e: SubmitEvent) {
		e.preventDefault();
		try {
			await api('/auth/password', { method: 'POST', body: pw });
			pw = { current_password: '', new_password: '' };
			error = '';
			notice = t('settings.passwordChanged');
		} catch (err) {
			error = (err as Error).message;
			notice = '';
		}
	}
</script>

<svelte:head><title>{t('settings.sections.account')} · Budgie</title></svelte:head>

<PageHeader
	title={t('settings.sections.account')}
	backHref="/settings"
	backLabel={t('nav.settings')}
	subtitle={t('settings.myAccount.intro')}
/>
{#if error}<div class="error">{error}</div>{/if}
{#if notice}<div class="ok">{notice}</div>{/if}

<div class="narrow">
	<section class="card">
		<h2><Languages size={20} /> {t('settings.language')}</h2>
		<RadioGroup options={languageOptions} value={language} label={t('settings.language')} onchange={setLanguage} />
		<p class="muted small">{t('settings.languageHint', { browser: browserLanguage })}</p>
	</section>

	<section class="card">
		<h2>{t('settings.changePassword')}</h2>
		<form class="row" onsubmit={changePassword}>
			<label>
				{t('settings.currentPassword')}
				<PasswordInput bind:value={pw.current_password} required autocomplete="current-password" />
			</label>
			<label>
				{t('settings.newPassword')}
				<PasswordInput bind:value={pw.new_password} minlength={8} required autocomplete="new-password" />
			</label>
			<button>{t('settings.change')}</button>
		</form>
	</section>
</div>

<style>
	.narrow {
		max-width: 56rem;
	}
	h2 {
		display: flex;
		align-items: center;
		gap: 0.5rem;
	}
</style>
