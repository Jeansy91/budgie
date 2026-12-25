<!--
	Tile in front of a transaction: the household's own logo for the payee, else the logo of a
	well-known company, else the initials of the payee.
-->
<script lang="ts">
	import { ICONS } from '#lib/brands/icons.ts';
	import { txBrand } from '#lib/brands/match.ts';
	import { avatarColor, initials, onColor } from '#lib/colors.ts';
	import { avatarName } from '#lib/merchants/merchants.ts';
	import LogoTile from '#lib/payees/LogoTile.svelte';
	import { logoImageUrl, matchLogo } from '#lib/payees/payeeLogos.ts';
	import { payeeLogos } from '#lib/payees/payeeLogos.svelte.ts';
	import type { Transaction } from '#lib/types.ts';

	let {
		tx,
		large = false,
		preview = false
	}: {
		tx: Pick<Transaction, 'custom_name' | 'linked_merchant' | 'payee' | 'booking_text' | 'purpose'>;
		/** Slightly bigger tile of the detail panel */
		large?: boolean;
		/** The big tile of the logo editor */
		preview?: boolean;
	} = $props();

	let brand = $derived(txBrand(tx));
	let icon = $derived(brand ? ICONS[brand] : null);
	let name = $derived(avatarName(tx));
	let logo = $derived(matchLogo(tx, payeeLogos.list));
	let logoUrl = $derived(logo ? logoImageUrl(logo) : null);
	/** An image that did not load: show what would be there without it */
	let failed = $state<string | null>(null);
</script>

{#if logoUrl && logoUrl !== failed}
	<span class="avatar" class:large class:preview>
		<LogoTile src={logoUrl} onerror={() => (failed = logoUrl)} />
	</span>
{:else if icon}
	<span class="avatar logo" class:large class:preview style:background={icon.color} style:color={onColor(icon.color)}>
		{#if icon.stroke}
			<svg
				class="line"
				viewBox={icon.viewBox ?? '0 0 24 24'}
				fill="none"
				stroke="currentColor"
				stroke-width="2.2"
				stroke-linecap="round"
				stroke-linejoin="round"
				aria-hidden="true"
			>
				<path d={icon.path} />
				{#if icon.fillPath}<path d={icon.fillPath} fill="currentColor" stroke="none" />{/if}
			</svg>
		{:else}
			<svg viewBox={icon.viewBox ?? '0 0 24 24'} fill="currentColor" aria-hidden="true"><path d={icon.path} /></svg>
		{/if}
	</span>
{:else}
	<span class="avatar" class:large class:preview style:background={avatarColor(name)}>{initials(name)}</span>
{/if}

<style>
	.avatar {
		flex: none;
		display: grid;
		place-items: center;
		width: 2.6rem;
		height: 2.6rem;
		border-radius: 14px;
		color: #fff;
		font-weight: 700;
		font-size: 0.85rem;
	}
	.large {
		width: 2.75rem;
		height: 2.75rem;
		font-size: 0.9rem;
	}
	.preview {
		width: 4.5rem;
		height: 4.5rem;
		border-radius: 23px;
		font-size: 1.45rem;
	}
	/* The thin ring keeps very dark tiles visible in dark mode and very light ones in light mode */
	.logo {
		box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--text) 16%, transparent);
	}
	svg {
		width: 66%;
		height: 66%;
	}
	/* Line drawings have their own padding and look small at the size of the filled logos */
	.line {
		width: 76%;
		height: 76%;
	}
</style>
