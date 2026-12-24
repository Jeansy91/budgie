<script lang="ts">
	import { ActionMenu, Modal, PasswordInput, RadioGroup, Switch } from '#lib/ui/index.ts';
	import BankCard from '#lib/accounts/bank/BankCard.svelte';
	import BankPicker from '#lib/accounts/bank/BankPicker.svelte';
	import SyncDialog from '#lib/accounts/bank/SyncDialog.svelte';
	import { groupAccountsByBank, splitByConnection } from '#lib/accounts/accounts.ts';
	import { api, listConnections, updateConnection } from '#lib/api.ts';
	import { timeOrDateTime } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import type { Account, Bank, BankConnection, FintsStatus, User } from '#lib/types.ts';
	import RefreshCw from '@lucide/svelte/icons/refresh-cw';
	import CircleAlert from '@lucide/svelte/icons/circle-alert';
	import ChevronDown from '@lucide/svelte/icons/chevron-down';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import Clock from '@lucide/svelte/icons/clock';
	import Lock from '@lucide/svelte/icons/lock';
	import Ellipsis from '@lucide/svelte/icons/ellipsis';
	import Plus from '@lucide/svelte/icons/plus';
	import Upload from '@lucide/svelte/icons/upload';

	/**
	 * The bank cards of the accounts page: one per own bank connection (fetch, automatic fetch, TAN, remove),
	 * then the accounts without such a connection grouped by bank.
	 */
	let {
		accounts,
		users,
		ready,
		canAdd = $bindable(false),
		onchanged,
		onupload
	}: {
		accounts: Account[];
		users: User[];
		/** The accounts are loaded */
		ready: boolean;
		/** Set to true when bank connections can be added */
		canAdd?: boolean;
		/** Accounts may have changed (fetch finished, connection added or removed) */
		onchanged: () => void;
		/** Open the CSV upload, preselecting an account if given */
		onupload: (accountId?: number) => void;
	} = $props();

	let status = $state<FintsStatus | null>(null);
	let connections = $state<BankConnection[]>([]);
	// Problems while loading (shown in the card)
	let error = $state('');
	// Problems of an action inside an open dialog (shown in that dialog)
	let modalError = $state('');

	// New connection
	let adding = $state(false);
	const emptyForm = () => ({ name: '', login: '', customer_id: '', server_url: '' });
	let bank = $state<Bank | null>(null);
	let form = $state(emptyForm());
	let advanced = $state(false);

	// Suggest name and server address when a bank is picked
	$effect(() => {
		if (!bank) return;
		form.name = bank.name.replace(/\s+(eG|AG|GmbH)$/i, '').slice(0, 100);
		form.server_url = bank.server_url ?? '';
		advanced = !bank.server_url;
	});

	let syncDialog = $state<SyncDialog>();

	// Row menu, remove and TAN dialogs
	let menuFor = $state<number | null>(null);
	let menuAnchor = $state<HTMLElement | null>(null);
	let removeFor = $state<BankConnection | null>(null);
	let tanFor = $state<BankConnection | null>(null);

	// The connection list is in (or failed): only then it is known which accounts have none
	let loaded = $state(false);

	async function load() {
		status = await api<FintsStatus>('/fints/status');
		canAdd = status.enabled;
		connections = await listConnections();
	}
	load()
		.catch((e) => (error = (e as Error).message))
		.finally(() => (loaded = true));

	const split = $derived(
		splitByConnection(
			accounts,
			connections.map((c) => c.id)
		)
	);
	const otherBanks = $derived(groupAccountsByBank(split.others));
	/** Accounts a CSV file can be imported into: cash accounts are filled by hand only */
	const importable = (list: Account[]) => list.filter((a) => !a.is_cash);
	const otherStatus = (list: Account[]) => {
		if (!importable(list).length) return t('accountsPage.byHand');
		return t(list.some((a) => a.bank_connection_id !== null) ? 'accountsPage.notYourConnection' : 'accountsPage.perCsv');
	};

	export function openAdd() {
		modalError = '';
		adding = true;
	}

	function closeAdd() {
		adding = false;
		form = emptyForm();
		bank = null;
		advanced = false;
	}

	async function addConnection(e: SubmitEvent) {
		e.preventDefault();
		modalError = '';
		if (!bank) {
			modalError = t('bank.chooseBankFirst');
			return;
		}
		try {
			await api('/fints/connections', {
				method: 'POST',
				body: {
					name: form.name,
					login: form.login,
					bank_code: bank.bank_code,
					server_url: form.server_url.trim() || null,
					customer_id: form.customer_id.trim() || null
				}
			});
			closeAdd();
			await load();
			onchanged();
		} catch (err) {
			modalError = (err as Error).message;
		}
	}

	async function removeConnection() {
		if (!removeFor) return;
		modalError = '';
		try {
			await api(`/fints/connections/${removeFor.id}`, { method: 'DELETE' });
			removeFor = null;
			await load();
			onchanged();
		} catch (err) {
			modalError = (err as Error).message;
		}
	}

	async function resetTanMechanism() {
		if (!tanFor) return;
		modalError = '';
		try {
			await updateConnection(tanFor.id, { reset_tan_mechanism: true });
			tanFor = null;
			await load();
		} catch (err) {
			modalError = (err as Error).message;
		}
	}

	// Automatic fetch
	const INTERVALS = [6, 12, 24];
	const intervalOptions = INTERVALS.map((h) => ({ value: h, label: t('bank.auto.every', { hours: h }) }));
	const pausedText = {
		tan_required: 'bank.auto.paused.tan_required',
		pin_rejected: 'bank.auto.paused.pin_rejected',
		locked: 'bank.auto.paused.locked',
		manual_sync_required: 'bank.auto.paused.manual_sync_required'
	} as const;
	// Connection whose automatic fetch dialog is open
	let autoId = $state<number | null>(null);
	const autoConn = $derived(connections.find((c) => c.id === autoId) ?? null);
	// Connection for which the "turn on" form is open
	let autoFor = $state<number | null>(null);
	let autoPin = $state('');
	let autoInterval = $state(12);

	function openAuto(c: BankConnection) {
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
			await load();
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

	// "More actions" menu of a connection row
	function toggleMenu(e: MouseEvent, c: BankConnection) {
		menuAnchor = menuFor === c.id ? null : (e.currentTarget as HTMLElement);
		menuFor = menuAnchor ? c.id : null;
	}

	function closeMenu() {
		menuFor = null;
		menuAnchor = null;
	}

	const menuConn = $derived(connections.find((c) => c.id === menuFor) ?? null);

	const menuItems = $derived.by(() => {
		const c = menuConn;
		if (!c) return [];
		return [
			...(status?.enabled ? [{ label: t('bank.auto.menu'), onselect: () => openAuto(c) }] : []),
			...(c.tan_mechanism_name
				? [
						{
							label: t('bank.changeTan'),
							onselect: () => {
								modalError = '';
								tanFor = c;
							}
						}
					]
				: []),
			{
				label: t('bank.remove'),
				danger: true,
				onselect: () => {
					modalError = '';
					removeFor = c;
				}
			}
		];
	});
	function statusText(c: BankConnection): string {
		const auto = status?.enabled && c.auto_sync_enabled;
		const next = auto && c.has_stored_pin && !c.auto_sync_paused_reason ? c.next_auto_sync_at : null;
		return [
			auto ? t('accountsPage.autoEvery', { hours: c.auto_sync_interval_hours }) : '',
			next ? t('bank.auto.nextShort', { when: timeOrDateTime(next) }) : '',
			c.last_sync_at ? t('accountsPage.lastFetched', { when: timeOrDateTime(c.last_sync_at) }) : t('accountsPage.neverFetched')
		]
			.filter(Boolean)
			.join(' · ');
	}
</script>

{#if error}<div class="error"><CircleAlert size={18} /> <span>{error}</span></div>{/if}

{#if status && !status.enabled}
	<div class="warn">
		<CircleAlert size={18} />
		<span>{t('bank.notConfigured')} <code>.env</code>: {status.missing.join(', ')}</span>
	</div>
{/if}

{#each connections as c (c.id)}
	<BankCard title={c.name} accounts={split.byConnection.get(c.id) ?? []} {users} empty={ready ? t('accountsPage.noAccountsYet') : ''}>
		{#snippet status()}
			<span class="muted small">{statusText(c)}</span>
			{#if canAdd && c.auto_sync_enabled && c.auto_sync_paused_reason}
				<span class="small hint-warn"><CircleAlert size={14} /> <span>{t(pausedText[c.auto_sync_paused_reason])}</span></span>
			{:else if canAdd && c.auto_sync_enabled && !c.has_stored_pin}
				<span class="small hint-warn"><CircleAlert size={14} /> <span>{t('bank.auto.needsPin')}</span></span>
			{/if}
			{#if c.last_error && !c.auto_sync_paused_reason}<span class="small err break-anywhere">{c.last_error}</span>{/if}
		{/snippet}
		{#snippet actions()}
			<button
				type="button"
				class="main"
				aria-label={t('bank.syncTitle', { name: c.name })}
				onclick={() => syncDialog?.openSync(c)}
				disabled={!canAdd}
			>
				<RefreshCw size={18} /> <span>{t('bank.fetch')}</span>
			</button>
			<button
				type="button"
				class="ghost icon"
				aria-label={`${t('bank.more')}: ${c.name}`}
				aria-haspopup="menu"
				aria-expanded={menuFor === c.id}
				onclick={(e) => toggleMenu(e, c)}
			>
				<Ellipsis size={20} />
			</button>
		{/snippet}
	</BankCard>
{/each}

{#if loaded && ready}
	{#each otherBanks as g (g.bank)}
		{@const targets = importable(g.accounts)}
		<BankCard title={g.bank} accounts={g.accounts} {users}>
			{#snippet status()}
				<span class="muted small">{otherStatus(g.accounts)}</span>
			{/snippet}
			{#snippet actions()}
				{#if targets.length}
					<button
						type="button"
						class="secondary main"
						aria-label={`${t('accountsPage.upload')}: ${g.bank}`}
						onclick={() => onupload(targets.length === 1 ? targets[0].id : undefined)}
					>
						<Upload size={18} /> <span>{t('accountsPage.upload')}</span>
					</button>
				{/if}
			{/snippet}
		</BankCard>
	{/each}

	<!-- Cash accounts alone do not count: the way to a bank account stays on offer -->
	{#if !connections.length && accounts.every((a) => a.is_cash)}
		<section class="card start">
			<h2>{t(accounts.length ? 'accountsPage.start.noBankTitle' : 'accountsPage.start.title')}</h2>
			<p class="muted">{t('accountsPage.start.bank')}</p>
			<p class="muted">{t('accountsPage.start.csv')}</p>
			<div class="row">
				{#if canAdd}
					<button type="button" onclick={openAdd}><Plus size={16} /> {t('bank.add')}</button>
				{/if}
				<button type="button" class="secondary" onclick={() => onupload()}><Upload size={16} /> {t('accountsPage.addCsv')}</button>
			</div>
		</section>
	{/if}
{/if}

<!-- Menu of a connection row -->
<ActionMenu anchor={menuFor === null ? null : menuAnchor} items={menuItems} label={menuConn?.name ?? ''} onclose={closeMenu} />

{#snippet errorBox()}
	{#if modalError}<div class="error"><CircleAlert size={18} /> <span>{modalError}</span></div>{/if}
{/snippet}

<!-- Fetch transactions -->
<SyncDialog
	bind:this={syncDialog}
	{connections}
	bind:modalError
	onfinished={async () => {
		await load();
		onchanged();
	}}
/>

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

<!-- Change the TAN mechanism -->
<Modal open={tanFor !== null} title={t('bank.changeTan')} width="26rem" onclose={() => (tanFor = null)}>
	{@render errorBox()}
	<p class="plain">{t('bank.changeTanBody', { name: tanFor?.tan_mechanism_name ?? '' })}</p>
	{#snippet footer()}
		<button type="button" class="ghost" onclick={() => (tanFor = null)}>{t('common.cancel')}</button>
		<button onclick={resetTanMechanism}>{t('bank.changeTan')}</button>
	{/snippet}
</Modal>

<!-- Remove a connection -->
<Modal open={removeFor !== null} title={t('bank.removeTitle')} width="26rem" onclose={() => (removeFor = null)}>
	{@render errorBox()}
	<p class="plain">{t('bank.confirmRemove', { name: removeFor?.name ?? '' })}</p>
	{#snippet footer()}
		<button type="button" class="ghost" onclick={() => (removeFor = null)}>{t('common.cancel')}</button>
		<button class="danger-solid" onclick={removeConnection}>{t('bank.remove')}</button>
	{/snippet}
</Modal>

<!-- New connection -->
<Modal open={adding} title={t('bank.add')} subtitle={t('bank.addSubtitle')} width="36rem" backdropClose={false} onclose={closeAdd}>
	<form class="add" id="add-connection-form" onsubmit={addConnection}>
		{@render errorBox()}
		<div class="field">
			<span>{t('bank.bank')}</span>
			<BankPicker bind:value={bank} />
		</div>
		{#if bank}
			<div class="row">
				<label class="grow">{t('common.name')} <input bind:value={form.name} required maxlength="100" /></label>
				<label class="grow">
					{t('bank.loginName')}
					<input
						bind:value={form.login}
						required
						autocomplete="off"
						placeholder={t('bank.loginNamePlaceholder')}
						title={t('bank.loginNameTitle')}
					/>
				</label>
			</div>
			<button type="button" class="link small toggle" onclick={() => (advanced = !advanced)} aria-expanded={advanced}>
				{t('bank.advanced')}
				{#if advanced}<ChevronDown size={16} />{:else}<ChevronRight size={16} />{/if}
			</button>
			{#if advanced}
				<div class="row">
					<label class="grow">
						{t('bank.serverUrl')}
						<input bind:value={form.server_url} type="url" placeholder="https://…" required={!bank.server_url} />
					</label>
					<label class="grow">
						{t('bank.customerId')}
						<input bind:value={form.customer_id} autocomplete="off" placeholder={t('common.optional')} />
					</label>
				</div>
				{#if !bank.server_url}
					<p class="muted small">{t('bank.noServerUrl')}</p>
				{/if}
			{/if}
			<p class="muted small">{t('bank.encryptedHint')}</p>
		{/if}
	</form>
	{#snippet footer()}
		<button type="button" class="ghost" onclick={closeAdd}>{t('common.cancel')}</button>
		<button form="add-connection-form" disabled={!bank}>{t('bank.saveLogin')}</button>
	{/snippet}
</Modal>

<style>
	.start p {
		margin: 0 0 0.6rem;
	}
	.start .row {
		margin-top: 1rem;
	}
	.err {
		color: var(--expense);
	}
	.stamp {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
	}
	.hint-warn {
		display: inline-flex;
		align-items: flex-start;
		gap: 0.3rem;
		color: var(--warn);
	}
	.hint-warn :global(svg) {
		flex: none;
		margin-top: 0.2rem;
	}
	/* Dialogs */
	.plain {
		margin: 0;
	}
	.auto-form,
	.add {
		display: flex;
		flex-direction: column;
		gap: 0.85rem;
	}
	.auto-form p,
	.add p {
		margin: 0;
	}
	.auto-form :global(.pw) {
		width: 100%;
	}
	.add .row {
		align-items: end;
	}
	.add .grow {
		flex: 1 1 14rem;
	}
	.add .grow input {
		width: 100%;
	}
	.add .toggle {
		align-self: flex-start;
	}
	button.danger-solid {
		background: var(--expense);
		box-shadow: none;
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
	.toggle {
		display: inline-flex;
		align-items: center;
		gap: 0.25rem;
	}
	.toggle :global(svg) {
		flex: none;
	}
</style>
