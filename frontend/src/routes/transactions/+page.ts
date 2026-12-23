import { redirect } from '@sveltejs/kit';
import type { PageLoad } from './$types';

/** The "uncategorized" and "AI review" filters moved to "Zu prüfen"; old links must not show an unfiltered list. */
export const load: PageLoad = ({ url }) => {
	if (url.searchParams.get('uncategorized') === '1' || url.searchParams.get('ai_review') === '1') {
		redirect(308, '/transactions/review');
	}
};
