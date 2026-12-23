import { redirect } from '@sveltejs/kit';

export function load({ params }: { params: { id: string } }) {
	redirect(308, `/accounts/${params.id}`);
}
