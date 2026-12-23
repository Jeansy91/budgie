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
	import Landmark from '@lucide/svelte/icons/landmark';
	import Tags from '@lucide/svelte/icons/tags';
	import Settings from '@lucide/svelte/icons/settings';
	import LogOut from '@lucide/svelte/icons/log-out';
	import { loadNavCounts, navCounts } from '#lib/navCounts.svelte.ts';
	import { clearPayeeLogos, loadPayeeLogos } from '#lib/payeeLogos.svelte.ts';
	import { isUnder } from '#lib/settingsStatus.ts';

	let { data, children } = $props();

	// The same entries in the sidebar and in the tab bar
	const nav: { href: string; key: MessageKey; icon: typeof LayoutDashboard }[] = [
		{ href: '/', key: 'nav.overview', icon: LayoutDashboard },
		{ href: '/transactions', key: 'nav.transactions', icon: Receipt },
		{ href: '/accounts', key: 'nav.accounts', icon: Landmark },
		{ href: '/categories', key: 'nav.categories', icon: Tags },
		{ href: '/settings', key: 'nav.settings', icon: Settings }
	];

	const active = (href: string) => isUnder(page.url.pathname, href);
	/** Things waiting for a review are shown on the transactions entry (0 = no badge) */
	const badge = (href: string) => (href === '/transactions' ? navCounts.review : 0);
	const badgeText = (count: number) => (count > 999 ? '999+' : String(count));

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
				{#each nav as item (item.href)}
					{@const count = badge(item.href)}
					<a href={item.href} class:active={active(item.href)} aria-current={active(item.href) ? 'page' : undefined}>
						<item.icon size={19} strokeWidth={2} />
						<span class="label">{t(item.key)}</span>
						{#if count > 0}
							<span class="count" aria-hidden="true">{badgeText(count)}</span>
							<span class="sr-only">{t('nav.reviewCount', { count })}</span>
						{/if}
					</a>
				{/each}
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
				{@const count = badge(item.href)}
				<a href={item.href} class:active={active(item.href)} aria-current={active(item.href) ? 'page' : undefined}>
					<span class="ic">
						<item.icon size={21} />
						{#if count > 0}<span class="count" aria-hidden="true">{badgeText(count)}</span>{/if}
					</span>
					<span class="name">{t(item.key)}</span>
					{#if count > 0}<span class="sr-only">{t('nav.reviewCount', { count })}</span>{/if}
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
		background: var(--warn-soft);
		color: var(--warn);
		font-size: 0.72rem;
		font-weight: 650;
		line-height: 1.4;
		text-align: center;
		font-variant-numeric: tabular-nums;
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
			left: 0.5rem;
			right: 0.5rem;
			bottom: calc(0.75rem + env(safe-area-inset-bottom));
			gap: 0;
			padding: 0.3rem;
			border-radius: 22px;
			background: color-mix(in srgb, var(--surface) 88%, transparent);
			backdrop-filter: blur(16px);
			border: 1px solid var(--border);
			box-shadow: var(--shadow-lg);
		}
		/* Sized by their labels, so the longest one is not cut off on narrow phones */
		.tabbar a {
			flex: 1 1 auto;
			display: flex;
			flex-direction: column;
			align-items: center;
			gap: 0.15rem;
			padding: 0.45rem 0.1rem;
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
		.ic {
			position: relative;
			display: flex;
		}
		/* The badge floats over the icon; an opaque base keeps it readable on the active entry */
		.ic .count {
			position: absolute;
			top: -0.35rem;
			left: 0.85rem;
			min-width: 1.05rem;
			padding: 0 0.3rem;
			background: linear-gradient(var(--warn-soft), var(--warn-soft)) var(--surface);
			font-size: 0.62rem;
		}
	}
</style>
