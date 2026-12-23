import { redirect } from '@sveltejs/kit';
import type { PageLoad } from './$types';

/** The order review moved below "Zu prüfen"; old links and bookmarks keep working. */
export const load: PageLoad = ({ params }) => {
	redirect(308, `/transactions/review/${params.merchantId}`);
};
