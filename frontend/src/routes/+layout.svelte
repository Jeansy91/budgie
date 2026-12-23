<script lang="ts">
	import '../app.css';
	import { untrack } from 'svelte';
	import { page } from '$app/state';
	import { afterNavigate, goto, invalidateAll } from '$app/navigation';
	import { api } from '#lib/api.ts';
	import { initials } from '#lib/colors.ts';
	import Logo from '#lib/Logo.svelte';
	import { getLocale, t, type MessageKey } from '#lib/i18n/index.svelte.ts';
	import LayoutDashboard from '@lucide/svelte/icons/layout-dashboard';
	import Receipt from '@lucide/svelte/icons/receipt';
	import FileUp from '@lucide/svelte/icons/file-up';
	import Tags from '@lucide/svelte/icons/tags';
	import WandSparkles from '@lucide/svelte/icons/wand-sparkles';
	import Settings from '@lucide/svelte/icons/settings';
	import LogOut from '@lucide/svelte/icons/log-out';
	import ChevronDown from '@lucide/svelte/icons/chevron-down';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import { loadNavCounts, navCounts } from '#lib/navCounts.svelte.ts';
	import { clearPayeeLogos, loadPayeeLogos } from '#lib/payeeLogos.svelte.ts';
	import { SETTINGS_SECTIONS } from '#lib/settingsSections.ts';
	import { isUnder } from '#lib/settingsStatus.ts';

	let { data, children } = $props();

	const nav: { href: string; key: MessageKey; icon: typeof LayoutDashboard }[] = [
		{ href: '/', key: 'nav.overview', icon: LayoutDashboard },
		{ href: '/transactions', key: 'nav.transactions', icon: Receipt },
		{ href: '/import', key: 'nav.import', icon: FileUp },
		{ href: '/categories', key: 'nav.categories', icon: Tags },
		{ href: '/rules', key: 'nav.rules', icon: WandSparkles }
	];

	const active = (href: string) => (href === '/' ? page.url.pathname === '/' : page.url.pathname.startsWith(href));

	// Settings tree: expanded while a settings page is open
	let inSettings = $derived(isUnder(page.url.pathname, '/settings'));
	const sectionActive = (href: string) => isUnder(page.url.pathname, href);
	/** Badge count of a settings sub-item (0 = no badge) */
	const sectionCount = (id: string) => (id === 'merchants' ? navCounts.merchants : id === 'ai' ? navCounts.ai : 0);

	// Counters are refreshed after every navigation (also on the first load)
	afterNavigate(() => {
		if (data.me) loadNavCounts();
	});

	// Own payee logos: loaded once per signed-in user
	$effect(() => {
		const userId = data.me?.id;
		untrack(() => (userId === undefined ? clearPayeeLogos() : loadPayeeLogos(userId)));
	});

	async function logout() {
		await api('/auth/logout', { method: 'POST' });
		await invalidateAll();
		await goto('/login');
	}
</script>

{#if data.me}
	<div class="shell">
		<aside class="sidebar">
			<a class="brand" href="/"><Logo size={34} /> <span>Budgie</span></a>
			<nav>
				<span class="group-label">{t('nav.groupMenu')}</span>
				{#each nav as item (item.href)}
					<a href={item.href} class:active={active(item.href)}>
						<item.icon size={19} strokeWidth={2} />
						<span class="label">{t(item.key)}</span>
						{#if item.href === '/transactions' && navCounts.uncategorized > 0}
							<span class="count neutral">{navCounts.uncategorized}</span>
						{/if}
					</a>
				{/each}
				<span class="group-label manage">{t('nav.groupManage')}</span>
				<a
					href="/settings"
					class:active={inSettings && page.url.pathname === '/settings'}
					class:open={inSettings}
					aria-expanded={inSettings}
				>
					<Settings size={19} />
					<span class="label">{t('nav.settings')}</span>
					{#if inSettings}<ChevronDown size={16} />{:else}<ChevronRight size={16} />{/if}
				</a>
				{#if inSettings}
					<div class="tree">
						{#each SETTINGS_SECTIONS as section (section.id)}
							{@const count = sectionCount(section.id)}
							<a
								href={section.href}
								class:active={sectionActive(section.href)}
								aria-current={sectionActive(section.href) ? 'page' : undefined}
							>
								<span class="dot" aria-hidden="true"></span>
								<span class="label">{t(section.key)}</span>
								{#if count > 0}<span class="count warn-pill">{count}</span>{/if}
							</a>
						{/each}
					</div>
				{/if}
			</nav>
			<div class="spacer"></div>
			<div class="me">
				<span class="avatar">{initials(data.me.display_name)}</span>
				<div class="who">
					<strong title={data.me.display_name}>{data.me.display_name}</strong>
					<span title={data.me.household_name}>{data.me.household_name}</span>
				</div>
				<button class="ghost icon" onclick={logout} title={t('nav.logout')} aria-label={t('nav.logout')}><LogOut size={18} /></button>
			</div>
		</aside>

		<header class="topbar">
			<a class="brand" href="/"><Logo size={30} /> <span>Budgie</span></a>
			<a href="/settings" class="avatar" title={t('nav.settings')}>{initials(data.me.display_name)}</a>
		</header>

		<main>
			<!-- Remount the page when the language changes, so data the API translates (category names) reloads -->
			{#key getLocale()}
				{@render children()}
			{/key}
		</main>

		<nav class="tabbar">
			{#each nav as item (item.href)}
				<a href={item.href} class:active={active(item.href)}>
					<item.icon size={21} />
					<span>{t(item.key)}</span>
				</a>
			{/each}
		</nav>
	</div>
{:else}
	{@render children()}
{/if}

<style>
	.shell {
		min-height: 100vh;
		/* Room for the fixed sidebar; main is centred in the remaining space */
		padding-left: 248px;
	}
	.sidebar {
		position: fixed;
		inset: 0 auto 0 0;
		width: 248px;
		display: flex;
		flex-direction: column;
		gap: 0.25rem;
		padding: 1.25rem 1rem;
		background: var(--surface);
		border-right: 1px solid var(--border);
	}
	.brand {
		display: flex;
		align-items: center;
		gap: 0.65rem;
		font-weight: 750;
		font-size: 1.2rem;
		letter-spacing: -0.02em;
		color: var(--text);
		text-decoration: none;
		padding: 0 0.5rem 1.5rem;
	}
	nav {
		display: flex;
		flex-direction: column;
		gap: 0.2rem;
	}
	.sidebar a:not(.brand) {
		display: flex;
		align-items: center;
		gap: 0.75rem;
		padding: 0.65rem 0.8rem;
		border-radius: var(--radius-sm);
		color: var(--muted);
		text-decoration: none;
		font-weight: 550;
		font-size: 0.93rem;
		transition:
			background 0.15s,
			color 0.15s;
	}
	.sidebar a:not(.brand):hover {
		background: var(--surface-2);
		color: var(--text);
	}
	.sidebar a.active {
		background: var(--accent-soft);
		color: var(--accent-strong);
	}
	.group-label {
		padding: 0.25rem 0.8rem 0.2rem;
		font-size: 0.7rem;
		font-weight: 650;
		text-transform: uppercase;
		letter-spacing: 0.08em;
		color: var(--faint);
	}
	.group-label.manage {
		margin-top: 0.9rem;
	}
	.sidebar .label {
		flex: 1;
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.count {
		flex: none;
		min-width: 1.35rem;
		padding: 0.05rem 0.45rem;
		border-radius: 999px;
		font-size: 0.72rem;
		font-weight: 650;
		line-height: 1.4;
		text-align: center;
		font-variant-numeric: tabular-nums;
	}
	.count.neutral {
		background: var(--surface-3);
		color: var(--muted);
	}
	.count.warn-pill {
		background: var(--warn-soft);
		color: var(--warn);
	}
	/* Sub-items of the settings: indented tree with a thin guide line */
	.tree {
		display: flex;
		flex-direction: column;
		gap: 0.1rem;
		margin: 0.1rem 0 0.2rem 1rem;
		padding-left: 0.35rem;
		border-left: 1px solid var(--border);
	}
	.sidebar .tree a:not(.brand) {
		gap: 0.5rem;
		padding: 0.42rem 0.55rem;
		font-size: 0.86rem;
		font-weight: 500;
	}
	.tree .dot {
		flex: none;
		width: 0.4rem;
		height: 0.4rem;
		border-radius: 999px;
		background: transparent;
	}
	.tree a.active .dot {
		background: var(--accent);
	}
	/* Settings labels may wrap onto a second line instead of being cut off */
	.sidebar .tree .label {
		overflow: visible;
		text-overflow: clip;
		white-space: normal;
		line-height: 1.25;
	}
	.spacer {
		flex: 1;
	}
	.me {
		display: flex;
		align-items: center;
		gap: 0.7rem;
		margin-top: 0.75rem;
		padding: 0.75rem 0.5rem 0;
		border-top: 1px solid var(--border);
	}
	.who {
		display: flex;
		flex-direction: column;
		min-width: 0;
		flex: 1;
		font-size: 0.85rem;
	}
	.who strong {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.who span {
		color: var(--muted);
		font-size: 0.78rem;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.avatar {
		display: grid;
		place-items: center;
		width: 2.2rem;
		height: 2.2rem;
		border-radius: 999px;
		background: var(--gradient);
		color: #fff;
		font-weight: 700;
		font-size: 0.8rem;
		text-decoration: none;
		flex: none;
	}
	main {
		/* 1920px of content plus the horizontal padding; wider screens get centred margins */
		max-width: calc(1920px + 5rem);
		margin-inline: auto;
		padding: 2rem 2.5rem 4rem;
		/* Pages query the real content width (viewport minus sidebar) via @container main */
		container: main / inline-size;
	}
	.topbar,
	.tabbar {
		display: none;
	}

	@media (max-width: 900px) {
		.shell {
			padding-left: 0;
		}
		.sidebar {
			display: none;
		}
		.topbar {
			display: flex;
			position: sticky;
			top: 0;
			z-index: 10;
			justify-content: space-between;
			align-items: center;
			padding: 0.75rem 1rem;
			background: color-mix(in srgb, var(--bg) 82%, transparent);
			backdrop-filter: blur(14px);
		}
		.topbar .brand {
			padding: 0;
		}
		main {
			padding: 0.5rem 1rem 6.5rem;
		}
		.tabbar {
			display: flex;
			flex-direction: row;
			position: fixed;
			z-index: 10;
			left: 0.75rem;
			right: 0.75rem;
			bottom: calc(0.75rem + env(safe-area-inset-bottom));
			justify-content: space-around;
			padding: 0.4rem;
			border-radius: 22px;
			background: color-mix(in srgb, var(--surface) 88%, transparent);
			backdrop-filter: blur(16px);
			border: 1px solid var(--border);
			box-shadow: var(--shadow-lg);
		}
		.tabbar a {
			flex: 1;
			display: flex;
			flex-direction: column;
			align-items: center;
			gap: 0.15rem;
			padding: 0.45rem 0;
			border-radius: 16px;
			color: var(--faint);
			text-decoration: none;
			font-size: 0.66rem;
			font-weight: 600;
		}
		.tabbar a.active {
			color: var(--accent-strong);
			background: var(--accent-soft);
		}
	}
</style>
