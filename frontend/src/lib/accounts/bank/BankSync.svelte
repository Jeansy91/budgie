<script lang="ts">
	import { ActionMenu, DatePicker, Modal, PasswordInput, RadioGroup, Switch } from '#lib/ui/index.ts';
	import BankCard from '#lib/accounts/bank/BankCard.svelte';
	import BankPicker from '#lib/accounts/bank/BankPicker.svelte';
	import { groupAccountsByBank, splitByConnection } from '#lib/accounts/accounts.ts';
	import { onDestroy } from 'svelte';
	import { api } from '#lib/api.ts';
	import { day, timeOrDateTime } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import { summarizeSync } from '#lib/accounts/bank/syncSummary.ts';
	import { syncProgress } from '#lib/accounts/bank/syncProgress.ts';
	import { SYNC_STEPS, isSyncActive, syncStepIndex } from '#lib/accounts/bank/syncStep.ts';
	import type { Account, Bank, BankConnection, FintsStatus, SyncJob, User } from '#lib/types.ts';
	import RefreshCw from '@lucide/svelte/icons/refresh-cw';
	import Smartphone from '@lucide/svelte/icons/smartphone';
	import KeyRound from '@lucide/svelte/icons/key-round';
	import LoaderCircle from '@lucide/svelte/icons/loader-circle';
	import CircleAlert from '@lucide/svelte/icons/circle-alert';
	import ListChecks from '@lucide/svelte/icons/list-checks';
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

	// Choice of TAN mechanism or device
	let choice = $state('');
	// Sync: the dialog is open while a connection is selected
	let syncId = $state<number | null>(null);
	const syncFor = $derived(connections.find((c) => c.id === syncId) ?? null);
	let pin = $state('');
	let startDate = $state('');
	const today = new Date().toLocaleDateString('sv-SE'); // YYYY-MM-DD in local time
	let tan = $state('');
	let job = $state<SyncJob | null>(null);
	let timer: ReturnType<typeof setTimeout> | undefined;
	// Polling or cancelling failed: the dialog may be left although the job state is unknown
	let stuck = $state(false);
	// Expanded list: accounts without news in the sync result
	let showQuiet = $state(false);

	const active = $derived(isSyncActive(job));
	const step = $derived(syncStepIndex(job));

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
		connections = await api<BankConnection[]>('/fints/connections');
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
			await api(`/fints/connections/${tanFor.id}`, { method: 'PATCH', body: { reset_tan_mechanism: true } });
			tanFor = null;
			await load();
		} catch (err) {
			modalError = (err as Error).message;
		}
	}

	async function sendChoice(e: SubmitEvent) {
		e.preventDefault();
		if (!job || !choice) return;
		try {
			job = await api<SyncJob>(`/fints/jobs/${job.id}/choice`, { method: 'POST', body: { option: choice } });
			choice = '';
		} catch (err) {
			modalError = (err as Error).message;
		}
	}

	function openSync(c: BankConnection) {
		clearTimeout(timer);
		syncId = c.id;
		job = null;
		pin = '';
		tan = '';
		startDate = '';
		modalError = '';
		stuck = false;
		showQuiet = false;
	}

	async function startSync(e: SubmitEvent) {
		e.preventDefault();
		if (!syncFor) return;
		modalError = '';
		showQuiet = false;
		try {
			job = await api<SyncJob>(`/fints/connections/${syncFor.id}/sync`, {
				method: 'POST',
				body: { pin, start_date: startDate || null }
			});
			poll();
		} catch (err) {
			modalError = (err as Error).message;
		} finally {
			// Do not keep the PIN in the browser
			pin = '';
		}
	}

	async function poll() {
		if (!job) return;
		try {
			job = await api<SyncJob>(`/fints/jobs/${job.id}`);
		} catch (err) {
			modalError = (err as Error).message;
			stuck = true;
			return;
		}
		if (job.state === 'need_choice' && !job.options.some((o) => o.id === choice)) {
			choice = (job.options.find((o) => o.decoupled) ?? job.options[0])?.id ?? '';
		}
		if (isSyncActive(job)) {
			timer = setTimeout(poll, 1500);
		} else {
			await load();
			// Also after errors and cancelling: some accounts may have been fetched already
			onchanged();
		}
	}

	async function sendTan(e: SubmitEvent) {
		e.preventDefault();
		if (!job) return;
		try {
			job = await api<SyncJob>(`/fints/jobs/${job.id}/tan`, { method: 'POST', body: { tan } });
			tan = '';
		} catch (err) {
			modalError = (err as Error).message;
		}
	}

	async function cancel() {
		if (!job) return;
		try {
			job = await api<SyncJob>(`/fints/jobs/${job.id}/cancel`, { method: 'POST' });
		} catch (err) {
			modalError = (err as Error).message;
			stuck = true;
		}
	}

	function closeSync() {
		clearTimeout(timer);
		syncId = null;
		job = null;
		showQuiet = false;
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
			await api(`/fints/connections/${c.id}`, { method: 'PATCH', body });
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

	onDestroy(() => clearTimeout(timer));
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
			<button type="button" class="main" aria-label={t('bank.syncTitle', { name: c.name })} onclick={() => openSync(c)} disabled={!canAdd}>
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
<Modal
	open={syncFor !== null}
	title={t('bank.syncTitle', { name: syncFor?.name ?? '' })}
	subtitle={syncFor
		? `${t('bank.res.accounts', { count: syncFor.accounts.length })} · ${t('bank.login', { hint: syncFor.login_hint })}`
		: undefined}
	closable={!active || stuck}
	backdropClose={step !== 0}
	onclose={closeSync}
>
	{#if syncFor}
		<ol class="steps" aria-label={t('bank.steps.label')}>
			{#each SYNC_STEPS as s, i (s)}
				<li class:done={i < step} class:current={i === step} aria-current={i === step ? 'step' : undefined}>
					<span class="bar"></span>
					<span class="lbl">{t(`bank.steps.${s}`)}</span>
				</li>
			{/each}
		</ol>

		{@render errorBox()}

		{#if !job}
			<form class="stack" id="sync-pin-form" onsubmit={startSync}>
				<label>
					{t('bank.pin')}
					<PasswordInput bind:value={pin} required autocomplete="off" inputmode="numeric" />
				</label>
				<div class="field">
					<span>{t('bank.since')} <span class="muted small">({t('common.optional')})</span></span>
					<DatePicker bind:value={startDate} label={t('bank.since')} placeholder={t('budgetMenu.auto')} max={today} />
				</div>
				<p class="muted small">{t('bank.sinceHint')}</p>
			</form>
		{:else if job.state === 'need_choice'}
			<div class="tan">
				<span class="pulse"><ListChecks size={24} /></span>
				<form id="sync-choice-form" onsubmit={sendChoice}>
					<strong>{job.choice_kind === 'tan_medium' ? t('bank.chooseMedium') : t('bank.chooseMechanism')}</strong>
					<p class="muted small">
						{job.choice_kind === 'tan_medium' ? t('bank.chooseMediumHint') : t('bank.chooseMechanismHint')}
					</p>
					<RadioGroup
						variant="list"
						label={job.choice_kind === 'tan_medium' ? t('bank.tanMedium') : t('bank.tanMechanism')}
						options={job.options.map((o) => ({
							value: o.id,
							label: o.decoupled ? `${o.name} (${t('bank.appApproval')})` : o.name
						}))}
						bind:value={choice}
					/>
				</form>
			</div>
		{:else if job.state === 'need_tan' && job.decoupled}
			<div class="tan">
				<span class="pulse"><Smartphone size={26} /></span>
				<div>
					<strong>{t('bank.approveInApp')}</strong>
					{#if job.challenge}<p class="muted small">{job.challenge}</p>{/if}
					<p class="muted small">{t('bank.waiting')}</p>
				</div>
			</div>
		{:else if job.state === 'need_tan'}
			<div class="tan">
				<span class="pulse"><KeyRound size={24} /></span>
				<div>
					<strong>{t('bank.enterTan')}</strong>
					{#if job.challenge}<p class="muted small">{job.challenge}</p>{/if}
					{#if job.challenge_image}<img src={job.challenge_image} alt={t('bank.tanImage')} />{/if}
					{#if job.challenge_hhduc && !job.challenge_image}
						<p class="muted small">
							{t('bank.flickerCode')} <code class="break-anywhere">{job.challenge_hhduc}</code>
						</p>
					{/if}
					<form id="sync-tan-form" onsubmit={sendTan}>
						<input bind:value={tan} required autocomplete="one-time-code" inputmode="numeric" aria-label={t('bank.enterTan')} />
					</form>
				</div>
			</div>
		{:else if active}
			{@const prog = syncProgress(job)}
			<div class="progress-card" role="status">
				<div class="progress-row">
					<span class="progress-icon"><LoaderCircle size={20} /></span>
					<div class="progress-text">
						<strong class="progress-title">
							{[t('bank.syncRunning'), prog.account && t('bank.syncAccount', prog.account)].filter(Boolean).join(' · ')}
						</strong>
						<span class="muted small progress-msg" title={job.message}>{job.message}</span>
					</div>
				</div>
				<div
					class="bar-track"
					class:indeterminate={prog.percent === null}
					role="progressbar"
					aria-label={t('bank.syncRunning')}
					aria-valuemin="0"
					aria-valuemax="100"
					aria-valuenow={prog.percent ?? undefined}
				>
					<span style:width={prog.percent === null ? undefined : `${prog.percent}%`}></span>
				</div>
			</div>
		{:else if job.state === 'error'}
			<div class="error"><CircleAlert size={18} /> {job.error}</div>
		{:else if job.state === 'cancelled'}
			<p class="muted">{t('bank.cancelled')}</p>
		{:else}
			{@const sum = summarizeSync(job.results)}
			<div class="summary">
				<strong>{t('bank.res.newCount', { count: sum.imported })}</strong>
				<span class="muted small">
					{[
						t('bank.res.categorized', { count: sum.categorized }),
						t('bank.res.duplicates', { count: sum.duplicates }),
						t('bank.res.accounts', { count: sum.accounts }),
						sum.since ? t('bank.from', { date: day(sum.since) }) : ''
					]
						.filter(Boolean)
						.join(' · ')}
				</span>
			</div>
			{#if sum.withNew.length}
				<ul class="rows">
					{#each sum.withNew as r (r.iban)}
						<li>
							<span class="name">
								<span class="truncate">{r.account_name ?? r.iban}</span>
								{#if r.account_created}<span class="badge accent">{t('import.newAccount')}</span>{/if}
							</span>
							<span class="nums small">
								<b>{t('bank.res.newShort', { count: r.rows_imported })}</b>
								<span class="muted">{t('bank.res.categorizedShort', { count: r.rows_categorized })}</span>
							</span>
						</li>
					{/each}
				</ul>
			{/if}
			{#if sum.withoutNew.length}
				<button type="button" class="ghost small toggle quiet" onclick={() => (showQuiet = !showQuiet)} aria-expanded={showQuiet}>
					{t('bank.res.withoutNew', { count: sum.withoutNew.length })}
					{#if showQuiet}<ChevronDown size={16} />{:else}<ChevronRight size={16} />{/if}
				</button>
				{#if showQuiet}
					<ul class="quiet-list muted small">
						{#each sum.withoutNew as r (r.iban)}
							<li class="break-anywhere">{t('bank.res.existing', { name: r.account_name ?? r.iban, count: r.rows_duplicate })}</li>
						{/each}
					</ul>
				{/if}
			{/if}
			{#if sum.skipped.length}
				<ul class="skipped muted small">
					{#each sum.skipped as r (r.iban)}
						<li class="break-anywhere">
							<CircleAlert size={14} />
							<span>{t('bank.res.skipped', { name: r.account_name ?? r.iban, reason: r.skipped ?? '' })}</span>
						</li>
					{/each}
				</ul>
			{/if}
		{/if}
	{/if}

	{#snippet footer()}
		{#if !job}
			<button type="button" class="ghost" onclick={closeSync}>{t('common.cancel')}</button>
			<button form="sync-pin-form">{t('bank.fetch')}</button>
		{:else if job.state === 'need_choice'}
			<button type="button" class="ghost" onclick={cancel}>{t('common.cancel')}</button>
			<button form="sync-choice-form" disabled={!choice}>{t('bank.continue')}</button>
		{:else if job.state === 'need_tan' && !job.decoupled}
			<button type="button" class="ghost" onclick={cancel}>{t('common.cancel')}</button>
			<button form="sync-tan-form">{t('bank.send')}</button>
		{:else if active}
			<button type="button" class="ghost" onclick={cancel}>{t('common.cancel')}</button>
		{:else if job.state === 'error'}
			<button type="button" class="ghost" onclick={closeSync}>{t('common.close')}</button>
			{#if syncFor}<button type="button" class="secondary" onclick={() => openSync(syncFor)}>{t('bank.retry')}</button>{/if}
		{:else if job.state === 'cancelled'}
			<button type="button" class="secondary" onclick={closeSync}>{t('common.close')}</button>
		{:else}
			{@const sum = summarizeSync(job.results)}
			{#if sum.imported > 0}
				<a class="btn-link" href={sum.categorized < sum.imported ? '/transactions/review' : '/transactions?month=all'}>
					{t('bank.toBookings')} →
				</a>
			{/if}
			<button onclick={closeSync}>{t('bank.done')}</button>
		{/if}
	{/snippet}
</Modal>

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
	.stack,
	.auto-form,
	.add {
		display: flex;
		flex-direction: column;
		gap: 0.85rem;
	}
	.stack p,
	.auto-form p,
	.add p {
		margin: 0;
	}
	.stack :global(.pw),
	.auto-form :global(.pw) {
		width: 100%;
	}
	.stack :global(.select-trigger) {
		min-width: 10rem;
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
	/* Thin three-step progress indicator */
	.steps {
		display: grid;
		grid-template-columns: repeat(3, minmax(0, 1fr));
		gap: 0.5rem;
		list-style: none;
		margin: 0 0 1rem;
		padding: 0;
	}
	.steps li {
		display: flex;
		flex-direction: column;
		gap: 0.3rem;
		font-size: 0.75rem;
		font-weight: 600;
		color: var(--faint);
	}
	.steps .bar {
		height: 3px;
		border-radius: 999px;
		background: var(--border);
	}
	.steps li.done .bar,
	.steps li.current .bar {
		background: var(--gradient);
	}
	.steps li.current {
		color: var(--accent-strong);
	}
	.steps li.done {
		color: var(--muted);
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
	.tan {
		display: flex;
		align-items: flex-start;
		flex-wrap: wrap;
		gap: 1rem;
		padding: 1rem;
		border-radius: var(--radius-sm);
		background: var(--surface-2);
	}
	.tan > div,
	.tan > form {
		flex: 1;
		min-width: min(13rem, 100%);
		overflow-wrap: anywhere;
	}
	.tan p {
		margin: 0.25rem 0 0.5rem;
		white-space: pre-line;
	}
	.tan img {
		max-width: 220px;
		margin: 0.5rem 0;
		border-radius: 8px;
		background: #fff;
	}
	.tan input {
		width: 100%;
	}
	.pulse {
		display: grid;
		place-items: center;
		width: 3rem;
		height: 3rem;
		border-radius: 999px;
		background: var(--accent-soft);
		color: var(--accent-strong);
		flex: none;
		animation: pulse 1.6s ease-in-out infinite;
	}
	.progress-card {
		display: flex;
		flex-direction: column;
		gap: 0.75rem;
		padding: 0.85rem 1rem;
		border-radius: var(--radius-sm);
		background: var(--surface-2);
	}
	.progress-row {
		display: flex;
		align-items: center;
		gap: 0.85rem;
	}
	.progress-icon {
		display: grid;
		place-items: center;
		width: 2.25rem;
		height: 2.25rem;
		border-radius: 999px;
		background: var(--accent-soft);
		color: var(--accent-strong);
		flex: none;
	}
	.progress-icon :global(svg) {
		animation: spin 1s linear infinite;
	}
	.progress-text {
		display: flex;
		flex-direction: column;
		flex: 1;
		min-width: 0;
	}
	.progress-title {
		overflow-wrap: anywhere;
	}
	.progress-msg {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.bar-track {
		height: 4px;
		border-radius: 999px;
		background: var(--border);
		overflow: hidden;
	}
	.bar-track span {
		display: block;
		height: 100%;
		border-radius: inherit;
		background: var(--gradient);
		transition: width 0.4s ease;
	}
	.bar-track.indeterminate span {
		width: 35%;
		animation: slide 1.4s ease-in-out infinite;
	}
	@keyframes slide {
		from {
			transform: translateX(-100%);
		}
		to {
			transform: translateX(290%);
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.progress-icon :global(svg),
		.bar-track.indeterminate span,
		.pulse {
			animation: none;
		}
		.bar-track span {
			transition: none;
		}
		.bar-track.indeterminate span {
			width: 100%;
			opacity: 0.5;
		}
	}
	@keyframes pulse {
		50% {
			box-shadow: 0 0 0 10px transparent;
			transform: scale(1.06);
		}
		0%,
		100% {
			box-shadow: 0 0 0 0 color-mix(in srgb, var(--accent) 35%, transparent);
		}
	}
	@keyframes spin {
		to {
			transform: rotate(360deg);
		}
	}
	.summary {
		display: flex;
		flex-direction: column;
		gap: 0.15rem;
		padding: 0.8rem 1rem;
		margin-bottom: 0.5rem;
		border-radius: var(--radius-sm);
		background: var(--accent-soft);
	}
	.summary strong {
		font-size: 1.05rem;
	}
	.rows,
	.quiet-list,
	.skipped {
		list-style: none;
		margin: 0;
		padding: 0;
	}
	.rows li {
		display: grid;
		grid-template-columns: minmax(0, 1fr) auto;
		align-items: baseline;
		gap: 0.2rem 1rem;
		padding: 0.5rem 0.25rem;
		border-top: 1px solid var(--border);
	}
	.rows li:first-child {
		border-top: 0;
	}
	.name {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		min-width: 0;
		font-weight: 600;
	}
	.name .badge {
		flex: none;
	}
	.nums {
		display: flex;
		flex-wrap: wrap;
		justify-content: flex-end;
		gap: 0 0.75rem;
		white-space: nowrap;
	}
	.nums b {
		color: var(--accent-strong);
	}
	@media (max-width: 480px) {
		.rows li {
			grid-template-columns: minmax(0, 1fr);
		}
		.nums {
			justify-content: flex-start;
		}
	}
	.toggle {
		display: inline-flex;
		align-items: center;
		gap: 0.25rem;
	}
	.toggle :global(svg) {
		flex: none;
	}
	.quiet {
		margin: 0.25rem 0 0 -0.6rem;
	}
	.quiet-list {
		display: flex;
		flex-wrap: wrap;
		gap: 0.25rem 1.1rem;
		padding: 0.25rem 0.6rem 0.5rem;
	}
	.skipped {
		display: flex;
		flex-direction: column;
		gap: 0.25rem;
		margin-top: 0.5rem;
	}
	.skipped li {
		display: flex;
		align-items: flex-start;
		gap: 0.35rem;
	}
	.skipped :global(svg) {
		flex: none;
		margin-top: 0.15rem;
	}
	.btn-link {
		display: inline-flex;
		align-items: center;
		padding: 0.6rem 1.15rem;
		border-radius: 999px;
		background: var(--surface-2);
		color: var(--text);
		font-weight: 600;
		font-size: 0.92rem;
		text-decoration: none;
	}
	.btn-link:hover {
		background: var(--surface-3);
	}
</style>
