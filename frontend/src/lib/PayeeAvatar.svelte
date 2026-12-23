<!--
	Tile in front of a transaction: the logo of a well-known company, otherwise the initials of the payee.
-->
<script lang="ts">
	import { ICONS } from './brands/icons';
	import { txBrand } from './brands/match';
	import { avatarColor, initials, onColor } from './colors';
	import { avatarName } from './merchants';
	import type { Transaction } from './types';

	let {
		tx,
		large = false
	}: {
		tx: Pick<Transaction, 'custom_name' | 'linked_merchant' | 'payee' | 'booking_text'>;
		/** Slightly bigger tile of the detail panel */
		large?: boolean;
	} = $props();

	let brand = $derived(txBrand(tx));
	let icon = $derived(brand ? ICONS[brand] : null);
	let name = $derived(avatarName(tx));
</script>

{#if icon}
	<span class="avatar logo" class:large style:background={icon.color} style:color={onColor(icon.color)}>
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
	<span class="avatar" class:large style:background={avatarColor(name)}>{initials(name)}</span>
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
