<script lang="ts">
	import { DatePicker, Modal, PasswordInput, Popover, RadioGroup, Switch } from '#lib/ui/index.ts';
	import BankPicker from '#lib/BankPicker.svelte';
	import { onDestroy } from 'svelte';
	import { api } from '#lib/api.ts';
	import { dateTime, day, timeOrDateTime } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import { summarizeSync } from '#lib/syncSummary.ts';
	import { syncProgress } from '#lib/syncProgress.ts';
	import { SYNC_STEPS, isSyncActive, syncStepIndex } from '#lib/syncStep.ts';
	import type { Bank, BankConnection, FintsStatus, SyncJob } from '#lib/types.ts';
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

	let { onsynced }: { onsynced?: () => void } = $props();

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
	let menuAnchor = $state<HTMLElement>();
	let menuEl = $state<HTMLDivElement>();
	let removeFor = $state<BankConnection | null>(null);
	let tanFor = $state<BankConnection | null>(null);

	async function load() {
		status = await api<FintsStatus>('/fints/status');
		connections = await api<BankConnection[]>('/fints/connections');
	}
	load().catch((e) => (error = (e as Error).message));

	function openAdd() {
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
			if (job.state === 'done') onsynced?.();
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
		if (menuFor === c.id) {
			menuFor = null;
			return;
		}
		menuAnchor = e.currentTarget as HTMLElement;
		menuFor = c.id;
		// Move the focus into the menu
		requestAnimationFrame(() => menuEl?.querySelector<HTMLElement>('button')?.focus());
	}

	function menuKeydown(e: KeyboardEvent) {
		if (e.key === 'Escape') {
			e.preventDefault();
			menuFor = null;
			menuAnchor?.focus();
		} else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
			e.preventDefault();
			const items = [...(menuEl?.querySelectorAll<HTMLElement>('button') ?? [])];
			const i = items.indexOf(document.activeElement as HTMLElement);
			items[(i + (e.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length]?.focus();
		}
	}

	function fromMenu(action: (c: BankConnection) => void) {
		const c = connections.find((x) => x.id === menuFor);
		menuFor = null;
		if (c) action(c);
	}

	const menuConn = $derived(connections.find((c) => c.id === menuFor) ?? null);
	const lastText = (c: BankConnection) =>
		c.last_sync_at ? t('bank.lastShort', { when: dateTime(c.last_sync_at) }) : t('bank.neverSynced');

	onDestroy(() => clearTimeout(timer));
</script>

<section class="card fints">
	<div class="head">
		<span class="head-icon"><RefreshCw size={20} /></span>
		<div>
			<h2>{t('bank.title')}</h2>
			<p class="muted small">{t('bank.intro')}</p>
		</div>
	</div>

	{#if error}<div class="error"><CircleAlert size={18} /> {error}</div>{/if}

	{#if status && !status.enabled}
		<div class="warn">
			<CircleAlert size={18} />
			<span>{t('bank.notConfigured')} <code>.env</code>: {status.missing.join(', ')}</span>
		</div>
	{/if}

	{#each connections as c (c.id)}
		<div class="conn">
			<div class="who">
				<strong class="break-anywhere">{c.name}</strong>
				<span class="muted small">{t('bank.res.accounts', { count: c.accounts.length })} · {lastText(c)}</span>
				{#if status?.enabled && c.auto_sync_enabled}
					<span class="muted small stamp">
						<Clock size={14} />
						<span>
							{t('bank.auto.summary', { hours: c.auto_sync_interval_hours })}
							{#if c.has_stored_pin && !c.auto_sync_paused_reason && c.next_auto_sync_at}
								· {t('bank.auto.nextShort', { when: timeOrDateTime(c.next_auto_sync_at) })}
							{/if}
						</span>
					</span>
				{/if}
				{#if status?.enabled && c.auto_sync_enabled && c.auto_sync_paused_reason}
					<span class="small hint-warn"><CircleAlert size={14} /> <span>{t(pausedText[c.auto_sync_paused_reason])}</span></span>
				{:else if status?.enabled && c.auto_sync_enabled && !c.has_stored_pin}
					<span class="small hint-warn"><CircleAlert size={14} /> <span>{t('bank.auto.needsPin')}</span></span>
				{/if}
				{#if c.last_error && !c.auto_sync_paused_reason}<span class="small err break-anywhere">{c.last_error}</span>{/if}
			</div>
			<div class="actions">
				<button onclick={() => openSync(c)} disabled={!status?.enabled}>{t('bank.sync')}</button>
				<button
					type="button"
					class="ghost icon"
					aria-label={t('bank.more')}
					aria-haspopup="menu"
					aria-expanded={menuFor === c.id}
					onclick={(e) => toggleMenu(e, c)}
				>
					<Ellipsis size={20} />
				</button>
			</div>
		</div>
	{/each}

	{#if status?.enabled}
		{#if connections.length}
			<button class="link small add-link" onclick={openAdd}><Plus size={14} /> {t('bank.add')}</button>
		{:else}
			<button class="add-first" onclick={openAdd}><Plus size={16} /> {t('bank.add')}</button>
		{/if}
	{/if}
</section>

<!-- Menu of a connection row -->
<Popover
	bind:open={() => menuFor !== null, (v) => !v && (menuFor = null)}
	anchor={menuAnchor}
	matchWidth={false}
	minWidth={230}
	label={menuConn?.name ?? ''}
>
	<div class="menu" role="menu" tabindex="-1" bind:this={menuEl} onkeydown={menuKeydown}>
		{#if status?.enabled}
			<button type="button" role="menuitem" class="ghost" onclick={() => fromMenu(openAuto)}>{t('bank.auto.menu')}</button>
		{/if}
		{#if menuConn?.tan_mechanism_name}
			<button
				type="button"
				role="menuitem"
				class="ghost"
				onclick={() =>
					fromMenu((c) => {
						modalError = '';
						tanFor = c;
					})}
			>
				{t('bank.changeTan')}
			</button>
		{/if}
		<button
			type="button"
			role="menuitem"
			class="ghost danger-item"
			onclick={() =>
				fromMenu((c) => {
					modalError = '';
					removeFor = c;
				})}
		>
			{t('bank.remove')}
		</button>
	</div>
</Popover>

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
				<a class="btn-link" href={sum.categorized < sum.imported ? '/transactions?uncategorized=1' : '/transactions'}>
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
	.fints {
		margin-bottom: 1.5rem;
	}
	.head {
		display: flex;
		gap: 0.9rem;
		align-items: center;
		margin-bottom: 1rem;
	}
	.head h2 {
		margin: 0;
		font-size: 1.05rem;
	}
	.head p {
		margin: 0.1rem 0 0;
	}
	.head-icon {
		display: grid;
		place-items: center;
		width: 2.6rem;
		height: 2.6rem;
		border-radius: 14px;
		background: var(--gradient);
		color: #fff;
		flex: none;
	}
	.conn {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem 0.75rem;
		padding: 0.85rem 0;
		border-top: 1px solid var(--border);
	}
	.who {
		display: flex;
		flex-direction: column;
		gap: 0.1rem;
		/* Grow next to the buttons, but wrap them below before getting squeezed */
		flex: 1 1 14rem;
		min-width: 0;
	}
	.actions {
		display: flex;
		flex-wrap: wrap;
		gap: 0.4rem;
		align-items: center;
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
	.add-link {
		display: inline-flex;
		align-items: center;
		gap: 0.25rem;
		margin-top: 0.4rem;
	}
	.add-first {
		margin-top: 0.25rem;
	}
	/* Row menu (rendered in the popover layer) */
	.menu {
		display: flex;
		flex-direction: column;
		padding: 0.3rem;
	}
	.menu:focus {
		outline: none;
	}
	.menu button {
		justify-content: flex-start;
		width: 100%;
		padding: 0.6rem 0.75rem;
		border-radius: 10px;
		color: var(--text);
		font-weight: 500;
		text-align: left;
	}
	.menu button.danger-item {
		color: var(--expense);
	}
	.menu button.danger-item:hover {
		background: var(--expense-soft);
		color: var(--expense);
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
