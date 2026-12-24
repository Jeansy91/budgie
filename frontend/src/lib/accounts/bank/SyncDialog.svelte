<!--
	"Fetch transactions" dialog of a bank connection: PIN, TAN and choice of the TAN mechanism,
	progress of the running job and its result. Keep it mounted and open it with openSync().
-->
<script lang="ts">
	import { onDestroy } from 'svelte';
	import { DatePicker, Modal, PasswordInput, RadioGroup } from '#lib/ui/index.ts';
	import { api } from '#lib/api.ts';
	import { day } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import { summarizeSync } from '#lib/accounts/bank/syncSummary.ts';
	import { syncProgress } from '#lib/accounts/bank/syncProgress.ts';
	import { SYNC_STEPS, isSyncActive, syncStepIndex } from '#lib/accounts/bank/syncStep.ts';
	import type { BankConnection, SyncJob } from '#lib/types.ts';
	import Smartphone from '@lucide/svelte/icons/smartphone';
	import KeyRound from '@lucide/svelte/icons/key-round';
	import LoaderCircle from '@lucide/svelte/icons/loader-circle';
	import CircleAlert from '@lucide/svelte/icons/circle-alert';
	import ListChecks from '@lucide/svelte/icons/list-checks';
	import ChevronDown from '@lucide/svelte/icons/chevron-down';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';

	let {
		connections,
		modalError = $bindable(),
		onfinished
	}: {
		connections: BankConnection[];
		/** Problem of an action inside an open dialog, shared by the dialogs of the bank cards */
		modalError: string;
		/** The job ended: reload the connections and accounts */
		onfinished: () => Promise<void>;
	} = $props();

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
	// Raised on open, close and destroy: late answers of earlier requests are ignored
	let generation = 0;
	// Polling or cancelling failed: the dialog may be left although the job state is unknown
	let stuck = $state(false);
	// Expanded list: accounts without news in the sync result
	let showQuiet = $state(false);

	const active = $derived(isSyncActive(job));
	const step = $derived(syncStepIndex(job));

	async function sendChoice(e: SubmitEvent) {
		e.preventDefault();
		if (!job || !choice) return;
		const current = generation;
		try {
			const res = await api<SyncJob>(`/fints/jobs/${job.id}/choice`, { method: 'POST', body: { option: choice } });
			if (current !== generation) return;
			job = res;
			choice = '';
		} catch (err) {
			if (current !== generation) return;
			modalError = (err as Error).message;
		}
	}

	export function openSync(c: BankConnection) {
		clearTimeout(timer);
		generation++;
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
		const current = generation;
		try {
			const res = await api<SyncJob>(`/fints/connections/${syncFor.id}/sync`, {
				method: 'POST',
				body: { pin, start_date: startDate || null }
			});
			if (current !== generation) return;
			job = res;
			poll();
		} catch (err) {
			if (current === generation) modalError = (err as Error).message;
		} finally {
			// Do not keep the PIN in the browser. A later generation has cleared it already
			// and may hold a newly typed one.
			if (current === generation) pin = '';
		}
	}

	async function poll() {
		if (!job) return;
		const current = generation;
		let res: SyncJob;
		try {
			res = await api<SyncJob>(`/fints/jobs/${job.id}`);
		} catch (err) {
			if (current !== generation) return;
			modalError = (err as Error).message;
			stuck = true;
			return;
		}
		if (current === generation) {
			job = res;
			if (job.state === 'need_choice' && !job.options.some((o) => o.id === choice)) {
				choice = (job.options.find((o) => o.decoupled) ?? job.options[0])?.id ?? '';
			}
		}
		if (isSyncActive(res)) {
			if (current === generation) timer = setTimeout(poll, 1500);
		} else {
			// Also after errors and cancelling: some accounts may have been fetched already
			await onfinished();
		}
	}

	async function sendTan(e: SubmitEvent) {
		e.preventDefault();
		if (!job) return;
		const current = generation;
		try {
			const res = await api<SyncJob>(`/fints/jobs/${job.id}/tan`, { method: 'POST', body: { tan } });
			if (current !== generation) return;
			job = res;
			tan = '';
		} catch (err) {
			if (current !== generation) return;
			modalError = (err as Error).message;
		}
	}

	async function cancel() {
		if (!job) return;
		const current = generation;
		try {
			const res = await api<SyncJob>(`/fints/jobs/${job.id}/cancel`, { method: 'POST' });
			if (current === generation) job = res;
		} catch (err) {
			if (current !== generation) return;
			modalError = (err as Error).message;
			stuck = true;
		}
	}

	function closeSync() {
		clearTimeout(timer);
		generation++;
		syncId = null;
		job = null;
		pin = '';
		showQuiet = false;
	}

	onDestroy(() => {
		generation++;
		clearTimeout(timer);
	});
</script>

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

<style>
	.stack {
		display: flex;
		flex-direction: column;
		gap: 0.85rem;
	}
	.stack p {
		margin: 0;
	}
	.stack :global(.pw) {
		width: 100%;
	}
	.stack :global(.select-trigger) {
		min-width: 10rem;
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
