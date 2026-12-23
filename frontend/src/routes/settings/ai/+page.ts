import { redirect } from '@sveltejs/kit';

// The AI categorization is a tab of the categories
export function load() {
	redirect(308, '/categories/automation');
}
