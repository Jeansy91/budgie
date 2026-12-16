<script lang="ts">
	import { api } from '#lib/api.ts';
	import { percent } from '#lib/format.ts';
	import { LOCALES, browserLocale, t } from '#lib/i18n/index.svelte.ts';
	import { SETTINGS_SECTIONS, type SettingsSection } from '#lib/settingsSections.ts';
	import {
		accountsStatus,
		aiStatus,
		budgetStatus,
		csvStatus,
		languageStatus,
		merchantsStatus,
		transfersStatus,
		usersStatus,
		type TileStatus
	} from '#lib/settingsStatus.ts';
	import type { Account, AiStatus, BudgetSettings, CsvProfile, MerchantAccount, TransferSettings, User } from '#lib/types.ts';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';

	let { data } = $props();

	// Every tile loads its own data; a failing endpoint only leaves that tile without a status
	let accounts = $state<Account[] | null>(null);
	let transfers = $state<TransferSettings | null>(null);
	let merchants = $state<MerchantAccount[] | null>(null);
	let budget = $state<BudgetSettings | null>(null);
	let ai = $state<AiStatus | null>(null);
	let profiles = $state<CsvProfile[] | null>(null);
	let users = $state<User[] | null>(null);

	const quiet = <T,>(path: string, set: (v: T) => void) =>
		api<T>(path)
			.then(set)
			.catch(() => {});
	quiet<Account[]>('/accounts', (v) => (accounts = v));
	quiet<TransferSettings>('/transfers/settings', (v) => (transfers = v));
	quiet<MerchantAccount[]>('/merchants', (v) => (merchants = v));
	quiet<BudgetSettings>('/budget-month/settings', (v) => (budget = v));
	quiet<AiStatus>('/ai/status', (v) => (ai = v));
	quiet<CsvProfile[]>('/imports/csv/profiles', (v) => (profiles = v));
	quiet<User[]>('/users', (v) => (users = v));

	const labels = Object.fromEntries(LOCALES.map((l) => [l.code, l.label]));
	const tr = (key: string, params?: Record<string, string | number>) => t(key as Parameters<typeof t>[0], params);

	let status = $derived<Record<SettingsSection['id'], TileStatus | null>>({
		accounts: accounts && accountsStatus(accounts, tr),
		transfers: transfers && transfersStatus(transfers, tr),
		merchants: merchants && merchantsStatus(merchants, tr),
		budgetMonth: budget && budgetStatus(budget, tr),
		ai: ai && aiStatus(ai, percent, tr),
		csvProfiles: profiles && csvStatus(profiles, tr),
		users: users && usersStatus(users, tr),
		account: languageStatus(data.me?.language, labels, browserLocale(), tr)
	});

	const groups = $derived([
		{ id: 'data', title: t('settings.hub.groupData'), sections: SETTINGS_SECTIONS.filter((s) => s.group === 'data') },
		{ id: 'access', title: t('settings.hub.groupAccess'), sections: SETTINGS_SECTIONS.filter((s) => s.group === 'access') }
	]);
</script>

<svelte:head><title>{t('nav.settings')} · Budgie</title></svelte:head>

<div>
	<div class="page-head">
		<div>
			<span class="eyebrow break-anywhere">{data.me?.household_name}</span>
			<h1>{t('nav.settings')}</h1>
			<p>{t('settings.hub.intro')}</p>
		</div>
	</div>

	{#each groups as group (group.id)}
		<section class="group" aria-labelledby="group-{group.id}">
			<h2 id="group-{group.id}">{group.title}</h2>
			<div class="tiles">
				{#each group.sections as section (section.id)}
					{@const st = status[section.id]}
					<a class="tile" href={section.href} style:--tint={section.tint}>
						<span class="icon"><section.icon size={20} /></span>
						<strong class="title truncate">{t(section.key)}</strong>
						<span class="lines muted small">
							{#if st}
								{#each st.lines as line, i (i)}<span class="line">{line}</span>{/each}
							{:else}
								<span class="line">–</span>
							{/if}
						</span>
						{#if st?.badge}<span class="pill">{st.badge}</span>{/if}
						<span class="chev"><ChevronRight size={18} /></span>
					</a>
				{/each}
			</div>
		</section>
	{/each}
</div>

<style>
	.group {
		margin-bottom: 1.75rem;
	}
	.group h2 {
		margin-bottom: 0.75rem;
		font-size: 0.78rem;
		font-weight: 650;
		text-transform: uppercase;
		letter-spacing: 0.08em;
		color: var(--muted);
	}
	.tiles {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(min(300px, 100%), 1fr));
		gap: 1rem;
	}
	.tile {
		display: grid;
		grid-template-columns: auto minmax(0, 1fr) auto;
		grid-template-areas:
			'icon title chev'
			'icon lines chev'
			'icon badge chev';
		align-items: center;
		column-gap: 0.9rem;
		row-gap: 0.1rem;
		padding: 1rem 1.1rem;
		border: 1px solid var(--border);
		border-radius: var(--radius);
		background: var(--surface);
		box-shadow: var(--shadow);
		color: var(--text);
		text-decoration: none;
		transition:
			border-color 0.15s,
			background 0.15s;
	}
	.tile:hover {
		border-color: var(--accent);
		background: var(--surface-2);
	}
	.tile:focus-visible {
		outline: none;
		box-shadow: var(--ring);
	}
	.icon {
		grid-area: icon;
		display: grid;
		place-items: center;
		width: 2.7rem;
		height: 2.7rem;
		border-radius: 14px;
		background: color-mix(in srgb, var(--tint) 16%, var(--surface));
		color: var(--tint);
	}
	.title {
		grid-area: title;
	}
	.lines {
		grid-area: lines;
		display: flex;
		flex-direction: column;
		min-width: 0;
	}
	.pill {
		grid-area: badge;
		justify-self: start;
		margin-top: 0.3rem;
		padding: 0.1rem 0.6rem;
		border-radius: 999px;
		background: var(--warn-soft);
		color: var(--warn);
		font-size: 0.75rem;
		font-weight: 650;
	}
	.chev {
		grid-area: chev;
		color: var(--faint);
		display: grid;
	}
	.tile:hover .chev {
		color: var(--accent-strong);
	}

	/* Phones: one card with compact rows, like a system settings list */
	@media (max-width: 640px) {
		.tiles {
			grid-template-columns: minmax(0, 1fr);
			gap: 0;
			border: 1px solid var(--border);
			border-radius: var(--radius);
			background: var(--surface);
			box-shadow: var(--shadow);
			overflow: hidden;
		}
		.tile {
			grid-template-columns: auto minmax(0, 1fr) auto;
			grid-template-areas:
				'icon title chev'
				'icon lines chev'
				'icon badge chev';
			column-gap: 0.75rem;
			padding: 0.75rem 0.9rem;
			border: 0;
			border-radius: 0;
			box-shadow: none;
			background: transparent;
		}
		.tile + .tile {
			border-top: 1px solid var(--border);
		}
		.icon {
			width: 2.3rem;
			height: 2.3rem;
			border-radius: 11px;
		}
		/* One status line per row */
		.line:not(:first-child) {
			display: none;
		}
		.line {
			overflow: hidden;
			text-overflow: ellipsis;
			white-space: nowrap;
		}
		/* Pill sits below the status line, left-aligned in the text column */
		.pill {
			margin-top: 0.3rem;
			justify-self: start;
		}
	}
</style>
