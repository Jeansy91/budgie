import { redirect } from '@sveltejs/kit';

// Part of the single settings page
export function load() {
	redirect(308, '/settings');
}
