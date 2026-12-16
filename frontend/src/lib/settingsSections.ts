import type { Component } from 'svelte';
import Landmark from '@lucide/svelte/icons/landmark';
import ArrowLeftRight from '@lucide/svelte/icons/arrow-left-right';
import ShoppingBag from '@lucide/svelte/icons/shopping-bag';
import CalendarArrowDown from '@lucide/svelte/icons/calendar-arrow-down';
import WandSparkles from '@lucide/svelte/icons/wand-sparkles';
import FileSpreadsheet from '@lucide/svelte/icons/file-spreadsheet';
import Users from '@lucide/svelte/icons/users';
import UserRound from '@lucide/svelte/icons/user-round';
import type { MessageKey } from './i18n/index.svelte';

export interface SettingsSection {
	id: 'accounts' | 'transfers' | 'merchants' | 'budgetMonth' | 'ai' | 'csvProfiles' | 'users' | 'account';
	href: string;
	key: MessageKey;
	icon: Component<{ size?: number }>;
	/** Accent colour of the tile icon */
	tint: string;
	group: 'data' | 'access';
}

/** Sub-pages of the settings, in the order of the sidebar tree and the overview tiles. */
export const SETTINGS_SECTIONS: SettingsSection[] = [
	{ id: 'accounts', href: '/settings/accounts', key: 'settings.sections.accounts', icon: Landmark, tint: '#10b981', group: 'data' },
	{
		id: 'transfers',
		href: '/settings/transfers',
		key: 'settings.sections.transfers',
		icon: ArrowLeftRight,
		tint: '#0ea5e9',
		group: 'data'
	},
	{ id: 'merchants', href: '/settings/merchants', key: 'settings.sections.merchants', icon: ShoppingBag, tint: '#f59e0b', group: 'data' },
	{
		id: 'budgetMonth',
		href: '/settings/budget-month',
		key: 'settings.sections.budgetMonth',
		icon: CalendarArrowDown,
		tint: '#14b8a6',
		group: 'data'
	},
	{ id: 'ai', href: '/settings/ai', key: 'settings.sections.ai', icon: WandSparkles, tint: '#8b5cf6', group: 'data' },
	{
		id: 'csvProfiles',
		href: '/settings/csv-profiles',
		key: 'settings.sections.csvProfiles',
		icon: FileSpreadsheet,
		tint: '#6366f1',
		group: 'data'
	},
	{ id: 'users', href: '/settings/users', key: 'settings.sections.users', icon: Users, tint: '#ec4899', group: 'access' },
	{ id: 'account', href: '/settings/account', key: 'settings.sections.account', icon: UserRound, tint: '#64748b', group: 'access' }
];
