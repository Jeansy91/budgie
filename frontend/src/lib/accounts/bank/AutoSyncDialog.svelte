<!--
	"Automatic fetch" dialog of a bank connection: turn it on or off, choose the interval and
	enter the PIN the server stores for it. Keep it mounted and open it with openAuto().
-->
<script lang="ts" module>
	/** Why the automatic fetch is paused (also shown on the bank card) */
	export const pausedText = {
		tan_required: 'bank.auto.paused.tan_required',
		pin_rejected: 'bank.auto.paused.pin_rejected',
		locked: 'bank.auto.paused.locked',
		manual_sync_required: 'bank.auto.paused.manual_sync_required'
	} as const;
</script>

<script lang="ts">
	import { Modal, PasswordInput, RadioGroup, Switch } from '#lib/ui/index.ts';
	import { updateConnection } from '#lib/api.ts';
	import { timeOrDateTime } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import type { BankConnection } from '#lib/types.ts';
	import CircleAlert from '@lucide/svelte/icons/circle-alert';
	import Clock from '@lucide/svelte/icons/clock';
	import Lock from '@lucide/svelte/icons/lock';

	let {
		connections,
		modalError = $bindable(),
		onreload
	}: {
		connections: BankConnection[];
		/** Problem of an action inside an open dialog, shared by the dialogs of the bank cards */
		modalError: string;
		/** A setting was saved: reload the connections */
		onreload: () => Promise<void>;
	} = $props();

	// Automatic fetch
	const INTERVALS = [6, 12, 24];
	const intervalOptions = INTERVALS.map((h) => ({ value: h, label: t('bank.auto.every', { hours: h }) }));
	// Connection whose automatic fetch dialog is open
	let autoId = $state<number | null>(null);
	const autoConn = $derived(connections.find((c) => c.id === autoId) ?? null);
	// Connection for which the "turn on" form is open
	let autoFor = $state<number | null>(null);
	let autoPin = $state('');
	let autoInterval = $state(12);

	export function openAuto(c: BankConnection) {
		modalError = '';
		autoFor = null;
		autoPin = '';
		autoId = c.id;
	}

	function closeAuto() {
		autoId = null;
		autoFor = null;
		autoPin = '';
	}

	async function patchAuto(c: BankConnection, body: Record<string, unknown>) {
		modalError = '';
		try {
			await updateConnection(c.id, body);
			autoFor = null;
			await onreload();
		} catch (err) {
			modalError = (err as Error).message;
		} finally {
			// Do not keep the PIN in the browser
			autoPin = '';
		}
	}

	function toggleAuto(c: BankConnection, on: boolean) {
		if (on) {
			autoFor = c.id;
			autoPin = '';
			autoInterval = c.auto_sync_interval_hours;
		} else if (autoFor === c.id && !c.auto_sync_enabled) {
			autoFor = null;
		} else {
			// Turning off also deletes the stored PIN on the server
			patchAuto(c, { auto_sync_enabled: false });
		}
	}

	function enableAuto(e: SubmitEvent, c: BankConnection) {
		e.preventDefault();
		patchAuto(c, { auto_sync_enabled: true, auto_sync_interval_hours: autoInterval, pin: autoPin });
	}
</script>

{#snippet errorBox()}
	{#if modalError}<div class="error"><CircleAlert size={18} /> <span>{modalError}</span></div>{/if}
{/snippet}

<!-- Automatic fetch -->
<Modal
	open={autoConn !== null}
	title={t('bank.auto.modalTitle', { name: autoConn?.name ?? '' })}
	subtitle={t('bank.auto.intro')}
	onclose={closeAuto}
>
	{#if autoConn}
		{@const c = autoConn}
		{@const needsPin = c.auto_sync_enabled && !c.has_stored_pin}
		{@const formOpen = autoFor === c.id || needsPin}
		<div class="auto">
			{@render errorBox()}
			<div class="auto-head">
				<Switch checked={c.auto_sync_enabled || autoFor === c.id} label={t('bank.auto.title')} onchange={(on) => toggleAuto(c, on)}>
					<strong>{t('bank.auto.title')}</strong>
				</Switch>
				{#if c.auto_sync_enabled && c.has_stored_pin && !c.auto_sync_paused_reason && c.next_auto_sync_at}
					<span class="muted small stamp">
						<Clock size={14} />
						{t('bank.auto.nextShort', { when: timeOrDateTime(c.next_auto_sync_at) })}
					</span>
				{/if}
			</div>
			{#if c.auto_sync_enabled && c.auto_sync_paused_reason}
				<div class="warn">
					<CircleAlert size={18} />
					<span>{t(pausedText[c.auto_sync_paused_reason])}</span>
				</div>
			{/if}
			{#if c.auto_sync_enabled && c.has_stored_pin}
				<RadioGroup
					options={intervalOptions}
					value={c.auto_sync_interval_hours}
					label={t('bank.auto.interval')}
					onchange={(h) => patchAuto(c, { auto_sync_interval_hours: h })}
				/>
			{/if}
			{#if formOpen}
				<form class="auto-form" onsubmit={(e) => enableAuto(e, c)}>
					{#if !c.auto_sync_ready}<p class="muted small">{t('bank.auto.enableFirstHint')}</p>{/if}
					<label>
						{t('bank.auto.pin')}
						<PasswordInput bind:value={autoPin} required autocomplete="off" inputmode="numeric" />
					</label>
					{#if !needsPin}
						<div class="field">
							<span>{t('bank.auto.interval')}</span>
							<RadioGroup options={intervalOptions} bind:value={autoInterval} label={t('bank.auto.interval')} />
						</div>
					{/if}
					<div class="row">
						<button>{needsPin ? t('bank.auto.savePin') : t('bank.auto.enable')}</button>
						{#if !needsPin}
							<button type="button" class="ghost" onclick={() => (autoFor = null)}>{t('common.cancel')}</button>
						{/if}
					</div>
					<p class="muted small note"><Lock size={14} /> {t('bank.auto.pinNote')}</p>
				</form>
			{/if}
		</div>
	{/if}
	{#snippet footer()}
		<button class="secondary" onclick={closeAuto}>{t('common.close')}</button>
	{/snippet}
</Modal>

<style>
	.stamp {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
	}
	.auto-form {
		display: flex;
		flex-direction: column;
		gap: 0.85rem;
	}
	.auto-form p {
		margin: 0;
	}
	.auto-form :global(.pw) {
		width: 100%;
	}
	.auto {
		display: flex;
		flex-direction: column;
		align-items: flex-start;
		gap: 0.85rem;
	}
	.auto > :global(.error),
	.auto > :global(.warn),
	.auto-form {
		align-self: stretch;
	}
	.auto :global(.warn),
	.auto :global(.error) {
		margin: 0;
	}
	.auto-head {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.4rem 1rem;
	}
	.note {
		display: flex;
		align-items: flex-start;
		gap: 0.35rem;
	}
	.note :global(svg) {
		flex: none;
		margin-top: 0.15rem;
	}
</style>
