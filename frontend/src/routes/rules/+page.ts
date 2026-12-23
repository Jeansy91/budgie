import { redirect } from '@sveltejs/kit';

// The rules are a tab of the categories
export function load() {
	redirect(308, '/categories/rules');
}
