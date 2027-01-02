<!--
	The entries for two-factor sign-in and passkeys in the "Just for me" list.
	The row styles (.entry, .item, .text, .subs) come from the settings page.
-->
<script lang="ts">
	import { deletePasskey, getSecurity } from '#lib/api.ts';
	import { passkeysSupported } from '#lib/auth/webauthn.ts';
	import { dateFormat } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import { Modal, SettingSubRow } from '#lib/ui/index.ts';
	import PasskeyDialog from '#lib/settings/security/PasskeyDialog.svelte';
	import TotpDialog from '#lib/settings/security/TotpDialog.svelte';
	import type { Passkey, SecurityStatus } from '#lib/types.ts';
	import Trash from '@lucide/svelte/icons/trash-2';

	let { onnotice, onerror }: { onnotice: (message: string) => void; onerror: (error: unknown) => void } = $props();

	const supported = passkeysSupported();
	let status = $state<SecurityStatus | null>(null);
	let dialog = $state<'setup' | 'renew' | 'disable' | 'passkey' | null>(null);
	let doomed = $state<Passkey | null>(null);
	let removing = $state(false);

	const load = () =>
		getSecurity()
			.then((s) => (status = s))
			.catch(onerror);
	load();

	const date = (iso: string) => dateFormat({ day: '2-digit', month: '2-digit', year: 'numeric' }).format(new Date(iso));

	function changed(message?: string) {
		if (message) onnotice(message);
		load();
	}

	async function remove() {
		if (!doomed) return;
		removing = true;
		try {
			await deletePasskey(doomed.id);
			onnotice(t('security.passkeyRemoved'));
		} catch (e) {
			onerror(e);
		}
		await load();
		doomed = null;
		removing = false;
	}
</script>

<div class="entry">
	<div class="item">
		<div class="text">
			<strong>{t('security.totp')}</strong>
			<span class="muted small">
				{#if !status}
					–
				{:else if status.totp_enabled}
					{t('security.totpOn')}
					{#if !status.totp_available}{t('security.totpKeyMissing')}{/if}
				{:else}
					{t(status.totp_available ? 'security.totpOff' : 'security.totpUnavailable')}
				{/if}
			</span>
		</div>
		{#if status && !status.totp_enabled && status.totp_available}
			<button type="button" class="secondary" aria-label={t('security.setupLabel')} onclick={() => (dialog = 'setup')}>
				{t('security.setup')}
			</button>
		{/if}
	</div>
	{#if status?.totp_enabled}
		<div class="subs">
			<SettingSubRow
				label={t('security.recovery')}
				value={t('security.recoveryLeft', { count: status.recovery_codes_left })}
				onclick={() => (dialog = 'renew')}
			/>
			<SettingSubRow label={t('security.turnOff')} onclick={() => (dialog = 'disable')} />
		</div>
	{/if}
</div>

<div class="entry">
	<div class="item passkeys">
		<div class="text">
			<strong>{t('security.passkeys')}</strong>
			<span class="muted small">{t('security.passkeysText')}</span>
			{#if !supported}<span class="muted small">{t('security.passkeysUnsupported')}</span>{/if}
		</div>
		{#if supported && status}
			<button type="button" class="secondary" onclick={() => (dialog = 'passkey')}>{t('security.addPasskey')}</button>
		{/if}
	</div>
	{#if status?.passkeys.length}
		<ul class="subs">
			{#each status.passkeys as key (key.id)}
				<li>
					<span class="text">
						<span class="name truncate" title={key.name}>{key.name}</span>
						<span class="muted small">{t('security.addedOn', { date: date(key.created_at) })}</span>
						<span class="muted small">
							{key.last_used_at ? t('security.lastUsed', { date: date(key.last_used_at) }) : t('security.neverUsed')}
						</span>
					</span>
					<button
						type="button"
						class="ghost icon remove"
						aria-label={t('security.removePasskey', { name: key.name })}
						title={t('security.removePasskey', { name: key.name })}
						onclick={() => (doomed = key)}
					>
						<Trash size={17} />
					</button>
				</li>
			{/each}
		</ul>
	{/if}
</div>

{#if dialog === 'passkey'}
	<PasskeyDialog onclose={() => (dialog = null)} onchanged={changed} />
{:else if dialog}
	<TotpDialog mode={dialog} onclose={() => (dialog = null)} onchanged={changed} />
{/if}

<Modal open={doomed !== null} title={t('security.removeTitle')} closable={!removing} onclose={() => (doomed = null)}>
	<p class="break-anywhere">{t('security.removeText', { name: doomed?.name ?? '' })}</p>
	{#snippet footer()}
		<button type="button" class="secondary" disabled={removing} onclick={() => (doomed = null)}>{t('common.cancel')}</button>
		<button type="button" class="danger" disabled={removing} onclick={remove}>{t('security.remove')}</button>
	{/snippet}
</Modal>

<style>
	.passkeys {
		flex-wrap: wrap;
		gap: 0.6rem 1rem;
	}
	.passkeys .text {
		flex-basis: 14rem;
	}
	ul {
		list-style: none;
		padding: 0;
	}
	li {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		padding: 0.5rem 0.35rem 0.5rem 0.9rem;
	}
	.name {
		font-size: 0.9rem;
		font-weight: 550;
	}
	.remove {
		flex: none;
		width: 2.75rem;
		height: 2.75rem;
	}
</style>
