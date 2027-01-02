<script module lang="ts">
	// A save started while leaving the page; the next visit loads after it
	let leaving: Promise<unknown> = Promise.resolve();
</script>

<script lang="ts">
	import { onDestroy } from 'svelte';
	import {
		api,
		getBudgetSettings,
		getTransferSettings,
		listCategories,
		listUsers,
		logoutUser,
		resetProtection,
		saveBudgetSettings,
		saveTransferSettings
	} from '#lib/api.ts';
	import { goto, invalidateAll } from '$app/navigation';
	import { ActionMenu, Checkbox, Modal, PasswordInput, RadioGroup, Switch, SettingSubRow, type MenuItem } from '#lib/ui/index.ts';
	import SecuritySettings from '#lib/settings/security/SecuritySettings.svelte';
	import BudgetMonthSettings from '#lib/settings/BudgetMonthSettings.svelte';
	import TransferSettingsForm from '#lib/settings/TransferSettings.svelte';
	import DayStepper from '#lib/DayStepper.svelte';
	import { settingsSaver } from '#lib/settings/settingsSaver.ts';
	import { salarySummary } from '#lib/settings/settingsSummary.ts';
	import { initials } from '#lib/colors.ts';
	import { LOCALES, browserLocale, t, type Locale } from '#lib/i18n/index.svelte.ts';
	import { loadNavCounts } from '#lib/navCounts.svelte.ts';
	import type { BudgetSettings, Category, TransferSettings, User } from '#lib/types.ts';
	import Plus from '@lucide/svelte/icons/plus';
	import Ellipsis from '@lucide/svelte/icons/ellipsis';
	import LogOut from '@lucide/svelte/icons/log-out';

	let { data } = $props();

	let error = $state('');
	let notice = $state('');
	const fail = (e: unknown) => {
		error = (e as Error).message;
		notice = '';
	};

	// --- So rechnet Budgie ---
	let budget = $state<BudgetSettings | null>(null);
	let transfers = $state<TransferSettings | null>(null);
	// For the names in the salary sub-row; without them it shows the count
	let categories = $state<Category[]>([]);
	let dialog = $state<'budget' | 'transfers' | 'user' | 'password' | null>(null);
	// Result of the last save, shown in the row it belongs to
	let budgetSaved = $state('');
	let transfersSaved = $state('');
	let saving = false;

	function putBudget({ shifted_count, ...body }: BudgetSettings, keepalive = false) {
		return saveBudgetSettings(body, { keepalive });
	}
	// Switch and days save through one queue; every save reassigns transactions,
	// so clicks on the days are collected first
	const budgetSaver = settingsSaver<BudgetSettings>({
		keys: ['salary_shift_enabled', 'salary_shift_days'],
		delay: 600,
		current: () => budget,
		send: (s) => putBudget(s),
		saved: showBudget,
		failed: (e) => {
			budgetSaved = '';
			fail(e);
		}
	});
	onDestroy(() => (leaving = budgetSaver.flush()));
	/** Closing or reloading the tab: the request has to outlive the page */
	function saveOnUnload() {
		const s = budgetSaver.unsaved();
		if (s) putBudget(s, true).catch(fail);
	}

	leaving
		.then(() => getBudgetSettings())
		.then((s) => {
			budgetSaver.confirm(s);
			budget = s;
		})
		.catch(fail);
	listCategories()
		.then((c) => (categories = c))
		.catch(() => {});
	getTransferSettings()
		.then((s) => (transfers = s))
		.catch(fail);

	/** Saved in the dialog */
	function budgetChanged(s: BudgetSettings) {
		budgetSaver.confirm(s);
		showBudget(s);
	}
	function showBudget(s: BudgetSettings) {
		budget = s;
		error = '';
		budgetSaved = t('budget.saved', { count: s.shifted_count });
		loadNavCounts();
	}
	function transfersChanged(s: TransferSettings) {
		transfers = s;
		error = '';
		transfersSaved = t('transfers.saved', { count: s.changed });
		loadNavCounts();
	}

	function setDays(days: number) {
		if (!budget) return;
		budget.salary_shift_days = days;
		budgetSaver.schedule();
	}
	/** The dialog loads the settings itself, so pending changes are saved first */
	async function openBudget() {
		let ok: boolean;
		do ok = await budgetSaver.flush();
		while (budgetSaver.pending());
		// After an error the page shows it; do not cover it
		if (ok && dialog === null) open('budget');
	}

	/** The switches save at once: the current settings with only that flag changed */
	async function toggleDetection(on: boolean) {
		if (!transfers) return;
		if (saving) {
			transfers.auto_detect = !on;
			return;
		}
		saving = true;
		try {
			const body = { auto_detect: on, extra_accounts: transfers.extra_accounts };
			transfersChanged(await saveTransferSettings(body));
		} catch (e) {
			transfers.auto_detect = !on;
			transfersSaved = '';
			fail(e);
		}
		saving = false;
	}

	// --- Wer Budgie nutzt ---
	let users = $state<User[]>([]);
	let menu = $state<{ user: User; anchor: HTMLElement } | null>(null);
	let doomed = $state<User | null>(null);
	let deleting = $state(false);
	let adding = $state(false);
	let formError = $state('');
	const emptyUser = () => ({ username: '', display_name: '', password: '', is_admin: false });
	let newUser = $state(emptyUser());

	const loadUsers = () =>
		listUsers()
			.then((u) => (users = u))
			.catch(fail);
	loadUsers();

	let menuItems = $derived.by((): MenuItem[] => {
		const user = menu?.user;
		if (!user) return [];
		const reset = user.protected ? [{ label: t('settingsPage.resetProtection'), onselect: () => (unprotect = user) }] : [];
		return [...reset, { label: t('common.delete'), danger: true, onselect: () => (doomed = user) }];
	});

	let unprotect = $state<User | null>(null);
	let resetting = $state(false);

	async function reset() {
		if (!unprotect) return;
		resetting = true;
		try {
			await resetProtection(unprotect.id);
			done(t('settingsPage.protectionReset'));
		} catch (e) {
			fail(e);
		}
		await loadUsers();
		unprotect = null;
		resetting = false;
	}

	function done(message: string) {
		error = '';
		notice = message;
	}

	function open(which: 'budget' | 'transfers' | 'user' | 'password') {
		formError = '';
		newUser = emptyUser();
		pw = { current_password: '', new_password: '' };
		dialog = which;
	}

	async function addUser(e: SubmitEvent) {
		e.preventDefault();
		adding = true;
		try {
			await api('/users', { method: 'POST', body: newUser });
			dialog = null;
			error = '';
			notice = t('settings.userCreated');
			await loadUsers();
		} catch (err) {
			formError = (err as Error).message;
		}
		adding = false;
	}

	async function deleteUser() {
		if (!doomed) return;
		deleting = true;
		try {
			await api(`/users/${doomed.id}`, { method: 'DELETE' });
			error = '';
			notice = t('settings.userDeleted');
		} catch (e) {
			fail(e);
		}
		await loadUsers();
		doomed = null;
		deleting = false;
	}

	// --- Nur für mich ---
	// Language (per user; "auto" follows the browser)
	let language = $derived<Locale | 'auto'>(data.me?.language ?? 'auto');
	let languageOptions = $derived([
		{ value: 'auto' as const, label: t('settings.languageAuto') },
		...LOCALES.map((l) => ({ value: l.code, label: l.label }))
	]);
	const browserLanguage = LOCALES.find((l) => l.code === browserLocale())!.label;

	async function setLanguage(value: Locale | 'auto') {
		const previous = data.me?.language ?? 'auto';
		try {
			await api('/auth/me', { method: 'PATCH', body: { language: value === 'auto' ? null : value } });
			// The layout load applies the new preference (see +layout.ts)
			await invalidateAll();
		} catch (e) {
			language = previous;
			fail(e);
		}
	}

	let pw = $state({ current_password: '', new_password: '' });
	let changing = $state(false);

	async function changePassword(e: SubmitEvent) {
		e.preventDefault();
		changing = true;
		try {
			await api('/auth/password', { method: 'POST', body: pw });
			dialog = null;
			error = '';
			notice = t('settings.passwordChanged');
		} catch (err) {
			formError = (err as Error).message;
		}
		changing = false;
	}

	async function logout() {
		await budgetSaver.flush();
		await logoutUser();
		await invalidateAll();
		await goto('/login');
	}
</script>

<svelte:window onpagehide={saveOnUnload} />
<svelte:head><title>{t('nav.settings')} · Budgie</title></svelte:head>

<div class="settings">
	<div class="page-head">
		<div>
			<h1>{t('nav.settings')}</h1>
			<p class="subtitle">{t('settingsPage.subtitle')}</p>
		</div>
	</div>
	{#if error}<div class="error">{error}</div>{/if}
	{#if notice}<div class="ok" role="status">{notice}</div>{/if}

	<section aria-labelledby="calc-title">
		<h2 id="calc-title">{t('settingsPage.calcTitle')}</h2>
		<div class="card list">
			<div class="entry">
				<div class="item">
					<div class="text">
						<strong>{t('budget.shift')}</strong>
						<span class="muted small">{budget ? t('settingsPage.salaryText', { count: budget.salary_shift_days }) : '–'}</span>
						<span class="saved small" role="status">{budgetSaved}</span>
					</div>
					{#if budget}
						<Switch
							bind:checked={budget.salary_shift_enabled}
							onchange={() => budgetSaver.flush()}
							label={t('budget.shift')}
							class="main"
						/>
					{/if}
				</div>
				{#if budget}
					{@const off = !budget.salary_shift_enabled}
					<div class="subs">
						<SettingSubRow label={t('budget.window')} muted={off}>
							<DayStepper value={budget.salary_shift_days} onchange={setDays} disabled={off} class="large" />
						</SettingSubRow>
						<SettingSubRow
							label={t('settingsPage.salaryDetails')}
							value={salarySummary(budget, categories)}
							muted={off}
							onclick={openBudget}
						/>
					</div>
				{/if}
			</div>
			<div class="entry">
				<div class="item">
					<div class="text">
						<strong>{t('settingsPage.transfersTitle')}</strong>
						<span class="muted small">{transfers ? t('settingsPage.transfersText', { count: transfers.detected_count }) : '–'}</span>
						<span class="saved small" role="status">{transfersSaved}</span>
					</div>
					{#if transfers}
						<Switch bind:checked={transfers.auto_detect} onchange={toggleDetection} label={t('settingsPage.transfersTitle')} class="main" />
					{/if}
				</div>
				{#if transfers}
					<div class="subs">
						<SettingSubRow
							label={t('settingsPage.ownAccounts')}
							value={t('settingsPage.accountCount', { count: transfers.account_ibans.length + transfers.extra_accounts.length })}
							muted={!transfers.auto_detect}
							onclick={() => open('transfers')}
						/>
					</div>
				{/if}
			</div>
		</div>
	</section>

	<section aria-labelledby="users-title">
		<h2 id="users-title">{t('settingsPage.usersTitle')}</h2>
		<div class="card list">
			<ul>
				{#each users as u (u.id)}
					<li class="item user">
						<span class="av" aria-hidden="true">{initials(u.display_name)}</span>
						<span class="text">
							<strong class="truncate" title={u.display_name}>{u.display_name}</strong>
							<span class="muted small">{t(u.is_admin ? 'settingsPage.admin' : 'settingsPage.member')}</span>
						</span>
						{#if data.me?.is_admin && u.id !== data.me.id}
							<button
								type="button"
								class="ghost icon more"
								aria-label={t('settingsPage.userActions', { name: u.display_name })}
								title={t('settingsPage.userActions', { name: u.display_name })}
								aria-haspopup="menu"
								aria-expanded={menu?.user.id === u.id}
								onclick={(e) => (menu = menu?.user.id === u.id ? null : { user: u, anchor: e.currentTarget })}
							>
								<Ellipsis size={18} />
							</button>
						{/if}
					</li>
				{/each}
			</ul>
			{#if data.me?.is_admin}
				<div class="item">
					<button type="button" class="link add" onclick={() => open('user')}>
						<Plus size={17} />
						{t('settingsPage.addPerson')}
					</button>
				</div>
			{/if}
		</div>
	</section>

	<section aria-labelledby="mine-title">
		<h2 id="mine-title">{t('settingsPage.mineTitle')}</h2>
		<div class="card list">
			<div class="item language">
				<div class="text">
					<strong>{t('settings.language')}</strong>
					<span class="muted small">{t('settingsPage.languageNow', { browser: browserLanguage })}</span>
				</div>
				<RadioGroup options={languageOptions} bind:value={language} label={t('settings.language')} onchange={setLanguage} />
			</div>
			<div class="item">
				<strong class="text">{t('auth.password')}</strong>
				<button type="button" class="secondary" aria-label={t('settings.changePassword')} onclick={() => open('password')}>
					{t('settings.change')}
				</button>
			</div>
			<SecuritySettings onnotice={done} onerror={fail} />
			<!-- With the sidebar the sign-out button is always at hand -->
			<div class="item signout">
				<strong class="text">{t('nav.logout')}</strong>
				<button type="button" class="ghost icon" aria-label={t('nav.logout')} title={t('nav.logout')} onclick={logout}>
					<LogOut size={18} />
				</button>
			</div>
		</div>
	</section>
</div>

<ActionMenu anchor={menu?.anchor ?? null} items={menuItems} label={menu?.user.display_name ?? ''} onclose={() => (menu = null)} />

{#if dialog === 'budget'}
	<BudgetMonthSettings onclose={() => (dialog = null)} onsaved={budgetChanged} />
{:else if dialog === 'transfers'}
	<TransferSettingsForm onclose={() => (dialog = null)} onsaved={transfersChanged} />
{/if}

<Modal open={dialog === 'user'} title={t('settingsPage.addPerson')} backdropClose={false} onclose={() => (dialog = null)}>
	<form id="add-user" class="fields" onsubmit={addUser}>
		<label>{t('common.name')} <input bind:value={newUser.display_name} required /></label>
		<label>
			{t('auth.username')}
			<input bind:value={newUser.username} required pattern="[A-Za-z0-9._\-]+" autocapitalize="none" autocomplete="off" />
		</label>
		<label>
			{t('auth.passwordMin')}
			<PasswordInput bind:value={newUser.password} minlength={8} required autocomplete="new-password" />
		</label>
		<Checkbox bind:checked={newUser.is_admin}>{t('settingsPage.admin')}</Checkbox>
		{#if formError}<div class="error">{formError}</div>{/if}
	</form>
	{#snippet footer()}
		<button type="button" class="secondary" onclick={() => (dialog = null)}>{t('common.cancel')}</button>
		<button type="submit" form="add-user" disabled={adding}>{t('settings.createUser')}</button>
	{/snippet}
</Modal>

<Modal open={doomed !== null} title={t('settingsPage.deleteTitle')} closable={!deleting} onclose={() => (doomed = null)}>
	<p class="break-anywhere">{t('settingsPage.deleteText', { name: doomed?.display_name ?? '' })}</p>
	{#snippet footer()}
		<button type="button" class="secondary" disabled={deleting} onclick={() => (doomed = null)}>{t('common.cancel')}</button>
		<button type="button" class="danger" disabled={deleting} onclick={deleteUser}>{t('common.delete')}</button>
	{/snippet}
</Modal>

<Modal open={unprotect !== null} title={t('settingsPage.resetProtection')} closable={!resetting} onclose={() => (unprotect = null)}>
	<p class="break-anywhere">{t('settingsPage.resetProtectionText', { name: unprotect?.display_name ?? '' })}</p>
	{#snippet footer()}
		<button type="button" class="secondary" disabled={resetting} onclick={() => (unprotect = null)}>{t('common.cancel')}</button>
		<button type="button" class="danger" disabled={resetting} onclick={reset}>{t('settingsPage.resetProtectionConfirm')}</button>
	{/snippet}
</Modal>

<Modal open={dialog === 'password'} title={t('settings.changePassword')} backdropClose={false} onclose={() => (dialog = null)}>
	<form id="change-password" class="fields" onsubmit={changePassword}>
		<label>
			{t('settings.currentPassword')}
			<PasswordInput bind:value={pw.current_password} required autocomplete="current-password" />
		</label>
		<label>
			{t('settings.newPassword')}
			<PasswordInput bind:value={pw.new_password} minlength={8} required autocomplete="new-password" />
		</label>
		{#if formError}<div class="error">{formError}</div>{/if}
	</form>
	{#snippet footer()}
		<button type="button" class="secondary" onclick={() => (dialog = null)}>{t('common.cancel')}</button>
		<button type="submit" form="change-password" disabled={changing}>{t('settings.change')}</button>
	{/snippet}
</Modal>

<style>
	.settings {
		max-width: 47.5rem;
	}
	section {
		margin-bottom: 1.5rem;
	}
	h2 {
		font-size: 1.1rem;
		margin: 0 0 0.75rem;
	}
	.list {
		padding: 0;
		margin: 0;
	}
	ul {
		list-style: none;
		margin: 0;
		padding: 0;
	}
	/* The :global(:where()) rules also style the entries of SecuritySettings */
	.settings :global(:where(.item)) {
		display: flex;
		align-items: center;
		gap: 1rem;
		min-height: 4.4rem;
		padding: 0.85rem 1.25rem;
	}
	.settings :global(:where(.entry + .entry, .entry + .item, .item + .entry, .item + .item)),
	li + li,
	ul:not(:empty) + .item {
		border-top: 1px solid var(--border);
	}
	.settings :global(:where(.text)) {
		flex: 1;
		display: flex;
		flex-direction: column;
		gap: 0.1rem;
		min-width: 0;
	}
	.saved {
		color: var(--accent-strong);
	}
	.saved:empty {
		display: none;
	}
	button.add {
		min-height: 2.75rem;
		font-weight: 600;
	}
	/* Sub-settings hang below their switch, closer to it than to the next entry */
	.settings :global(:where(.subs)) {
		margin: -0.35rem 1.25rem 0.9rem 2.25rem;
		background: var(--surface-2);
		border-radius: var(--radius-sm);
		overflow: hidden;
	}
	.settings :global(:where(.subs) > * + *) {
		border-top: 1px solid var(--border);
	}
	.subs :global(.stepper) {
		background: transparent;
		padding-right: 0;
	}
	.entry :global(.main) {
		min-height: 2.75rem;
		min-width: 2.75rem;
		justify-content: center;
	}
	.av {
		flex: none;
		display: grid;
		place-items: center;
		width: 2.2rem;
		height: 2.2rem;
		border-radius: 999px;
		background: var(--gradient);
		color: #fff;
		font-weight: 700;
		font-size: 0.78rem;
	}
	.more,
	.signout button {
		flex: none;
		width: 2.75rem;
		height: 2.75rem;
	}
	.settings :global(:where(.item) > button.secondary) {
		min-height: 2.75rem;
	}
	.language {
		flex-wrap: wrap;
		gap: 0.6rem 1rem;
	}
	.fields {
		display: flex;
		flex-direction: column;
		gap: 0.85rem;
	}
	.fields .error {
		margin: 0;
	}
	@media (min-width: 901px) {
		.signout {
			display: none;
		}
	}
	@media (max-width: 640px) {
		.subtitle {
			display: none;
		}
		.settings :global(:where(.item)) {
			padding: 0.85rem 1rem;
		}
		.settings :global(:where(.subs)) {
			margin-inline: 1rem;
		}
		.language .text {
			flex-basis: 100%;
		}
	}
</style>
