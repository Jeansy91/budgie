<script lang="ts">
	import { api } from '#lib/api.ts';
	import { Modal } from '#lib/ui/index.ts';
	import { iban as formatIban } from '#lib/format.ts';
	import type { TransferSettings } from '#lib/types.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import Plus from '@lucide/svelte/icons/plus';
	import X from '@lucide/svelte/icons/x';

	/**
	 * Dialog with the own accounts used to detect transfers. The main switch is on
	 * the settings page and is saved there.
	 */
	let { onclose, onsaved }: { onclose: () => void; onsaved: (s: TransferSettings) => void } = $props();

	let s = $state<TransferSettings | null>(null);
	let newName = $state('');
	let newIban = $state('');
	let error = $state('');
	let saving = $state(false);

	api<TransferSettings>('/transfers/settings')
		.then((settings) => (s = settings))
		.catch((e) => (error = e.message));

	const addIban = (e?: Event) => {
		e?.preventDefault();
		const name = newName.trim();
		const value = newIban.replace(/\s+/g, '').toUpperCase();
		if (!s || !name || !value) return;
		if (!s.extra_accounts.some((a) => a.iban === value)) s.extra_accounts = [...s.extra_accounts, { name, iban: value }];
		newName = '';
		newIban = '';
	};

	async function save() {
		if (!s) return;
		saving = true;
		try {
			const body = { auto_detect: s.auto_detect, extra_accounts: s.extra_accounts };
			onsaved(await api<TransferSettings>('/transfers/settings', { method: 'PUT', body }));
			onclose();
		} catch (e) {
			error = (e as Error).message;
			saving = false;
		}
	}
</script>

<Modal open title={t('transfers.title')} width="40rem" backdropClose={false} closable={!saving} {onclose}>
	<p class="muted small intro">{t('transfers.intro')}</p>
	<p class="muted small intro">{t('transfers.autoDetectHint')}</p>

	{#if s}
		<div class="body">
			<div class="opt col">
				<strong>{t('transfers.ownAccounts')}</strong>
				{#if s.account_ibans.length}
					<ul class="accounts">
						{#each s.account_ibans as a (a.iban)}
							<li><span>{a.name}</span> <span class="muted small">{formatIban(a.iban)}</span></li>
						{/each}
					</ul>
				{:else}
					<span class="muted small">{t('transfers.noOwnAccounts')}</span>
				{/if}
			</div>

			<div class="opt col">
				<div class="head">
					<strong>{t('transfers.extra')}</strong>
					<span class="muted small">{t('transfers.extraHint')}</span>
				</div>
				{#if s.extra_accounts.length}
					<ul class="accounts">
						{#each s.extra_accounts as a (a.iban)}
							<li>
								<span>{a.name}</span>
								<span class="muted small">{formatIban(a.iban)}</span>
								<button
									type="button"
									class="remove"
									aria-label={t('transfers.removeAccount', { name: a.name })}
									onclick={() => s && (s.extra_accounts = s.extra_accounts.filter((x) => x.iban !== a.iban))}
								>
									<X size={14} />
								</button>
							</li>
						{/each}
					</ul>
				{/if}
				<form class="add" onsubmit={addIban}>
					<input
						bind:value={newName}
						maxlength="100"
						placeholder={t('transfers.namePlaceholder')}
						aria-label={t('transfers.accountName')}
					/>
					<input bind:value={newIban} placeholder={t('transfers.extraPlaceholder')} aria-label={t('transfers.ibanLabel')} />
					<button type="submit" class="secondary" disabled={!newName.trim() || !newIban.trim()}>
						<Plus size={15} />
						{t('transfers.addIban')}
					</button>
				</form>
			</div>
		</div>
	{/if}
	{#snippet footer()}
		{#if error}<div class="error">{error}</div>{/if}
		<button type="button" class="secondary" onclick={onclose} disabled={saving}>{t('common.cancel')}</button>
		<button type="button" onclick={save} disabled={!s || saving}>{saving ? t('common.saving') : t('common.save')}</button>
	{/snippet}
</Modal>

<style>
	.intro {
		margin: 0 0 0.75rem;
	}
	.error {
		flex-basis: 100%;
		margin: 0;
	}
	.opt {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 1rem;
		padding: 0.9rem 0;
		border-top: 1px solid var(--border);
	}
	.opt.col {
		flex-direction: column;
		align-items: stretch;
	}
	.head {
		display: grid;
		gap: 0.15rem;
	}
	.accounts {
		list-style: none;
		margin: 0;
		padding: 0;
		display: grid;
		gap: 0.3rem;
	}
	.accounts li {
		display: flex;
		flex-wrap: wrap;
		gap: 0.2rem 0.75rem;
		align-items: baseline;
	}
	.accounts li .remove {
		margin-left: auto;
		display: grid;
		place-items: center;
		width: 1.6rem;
		height: 1.6rem;
		padding: 0;
		border-radius: 999px;
		background: transparent;
		color: var(--muted);
		box-shadow: none;
	}
	.accounts li .remove:hover {
		background: var(--surface-3);
		filter: none;
	}
	.add {
		display: flex;
		flex-wrap: wrap;
		gap: 0.45rem;
	}
	.add input {
		flex: 1 1 12rem;
		min-width: 0;
		border-radius: 999px;
		padding-top: 0.45rem;
		padding-bottom: 0.45rem;
	}
	.add button {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		border-radius: 999px;
		padding: 0.45rem 0.9rem;
		white-space: nowrap;
		flex: none;
	}
</style>
