import { api } from '#lib/api.ts';
import type { PayeeLogo } from '#lib/types.ts';

/** Own payee logos of the signed-in user's household, loaded once and shared by all avatars. */
export const payeeLogos = $state<{ list: PayeeLogo[] }>({ list: [] });

/** User the list was loaded for */
let owner: number | null = null;
let request = 0;

/** Reloads the list, after a change. Fails silently: without it the other logos are shown. */
export async function reloadPayeeLogos(): Promise<void> {
	const current = ++request;
	try {
		const list = await api<PayeeLogo[]>('/payee-logos');
		if (current === request) payeeLogos.list = list;
	} catch {
		if (current === request) owner = null; // try again on the next call
	}
}

export function loadPayeeLogos(userId: number): void {
	if (owner === userId) return;
	payeeLogos.list = [];
	owner = userId;
	void reloadPayeeLogos();
}

/** After signing out: the next user may belong to another household */
export function clearPayeeLogos(): void {
	owner = null;
	request++;
	payeeLogos.list = [];
}
