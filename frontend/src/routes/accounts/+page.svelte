<script lang="ts">
	import { listAccounts, listMerchants, listUsers } from '#lib/api.ts';
	import BankSync from '#lib/accounts/bank/BankSync.svelte';
	import CsvImport from '#lib/accounts/csv/CsvImport.svelte';
	import CsvTemplates from '#lib/accounts/csv/CsvTemplates.svelte';
	import MerchantSection from '#lib/merchants/MerchantSection.svelte';
	import { MERCHANT_KIND_INFO, MERCHANT_KINDS } from '#lib/merchants/kinds.ts';
	import { loadNavCounts } from '#lib/navCounts.svelte.ts';
	import { ActionMenu, type MenuItem } from '#lib/ui/index.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import type { Account, MerchantAccount, User } from '#lib/types.ts';
	import Plus from '@lucide/svelte/icons/plus';

	let accounts = $state<Account[]>([]);
	let users = $state<User[]>([]);
	let merchants = $state<MerchantAccount[]>([]);
	let accountsReady = $state(false);
	let merchantsReady = $state(false);
	let error = $state('');

	async function loadAccounts() {
		try {
			accounts = await listAccounts();
			accountsReady = true;
			error = '';
		} catch (e) {
			error = (e as Error).message;
		}
	}
	async function loadMerchants() {
		try {
			merchants = await listMerchants();
			merchantsReady = true;
		} catch (e) {
			error = (e as Error).message;
		}
	}
	loadAccounts();
	loadMerchants();
	// Only feeds the names behind "Private": the page works without
	listUsers()
		.then((u) => (users = u))
		.catch(() => {});

	/** After a fetch, an import or a delete */
	const refresh = () => {
		loadAccounts();
		loadMerchants();
		loadNavCounts();
	};

	let bankSync = $state<BankSync>();
	let shops = $state<MerchantSection>();
	let canAddBank = $state(false);
	// CSV dialog: open while set
	let csv = $state<{ accountId?: number } | null>(null);
	let templates = $state(false);

	let menuAnchor = $state<HTMLElement | null>(null);
	const menuItems = $derived<MenuItem[]>([
		{ label: t('accountsPage.addBank'), disabled: !canAddBank, onselect: () => bankSync?.openAdd() },
		{ label: t('accountsPage.addCsv'), onselect: () => (csv = {}) },
		...MERCHANT_KINDS.map((kind) => ({
			label: MERCHANT_KIND_INFO[kind].name,
			disabled: !merchantsReady,
			onselect: () => shops?.add(kind)
		})),
		{ label: t('accountsPage.templates.title'), onselect: () => (templates = true) }
	]);
</script>

<svelte:head><title>{t('accountsPage.title')} · Budgie</title></svelte:head>

<div class="accounts-page">
	<div class="page-head">
		<div>
			<h1>{t('accountsPage.title')}</h1>
			<p>{t('accountsPage.subtitle')}</p>
		</div>
		<button
			type="button"
			class="secondary add"
			aria-haspopup="menu"
			aria-expanded={menuAnchor !== null}
			onclick={(e) => (menuAnchor = menuAnchor ? null : e.currentTarget)}
		>
			<Plus size={18} />
			{t('common.add')}
		</button>
	</div>

	{#if error}<div class="error">{error}</div>{/if}

	<BankSync
		bind:this={bankSync}
		bind:canAdd={canAddBank}
		{accounts}
		{users}
		ready={accountsReady}
		onchanged={refresh}
		onupload={(accountId) => (csv = { accountId })}
	/>

	<MerchantSection bind:this={shops} {merchants} loaded={merchantsReady} onchanged={refresh} />
</div>

<ActionMenu anchor={menuAnchor} items={menuItems} label={t('common.add')} onclose={() => (menuAnchor = null)} />

{#if csv}
	<CsvImport
		{accounts}
		preselect={csv.accountId}
		onimported={refresh}
		ontemplates={() => {
			csv = null;
			templates = true;
		}}
		onclose={() => (csv = null)}
	/>
{/if}

{#if templates}
	<CsvTemplates onclose={() => (templates = false)} />
{/if}

<style>
	.accounts-page {
		max-width: 64rem;
	}
	.add {
		min-height: 2.75rem;
	}
</style>
