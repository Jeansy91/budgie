import { redirect } from '@sveltejs/kit';

// Moved: everything about accounts lives on /accounts
export function load() {
	redirect(308, '/accounts');
}
