import type { Account, User } from '#lib/types.ts';

export interface AccountGroup {
	bank: string;
	accounts: Account[];
}

const collator = new Intl.Collator(undefined, { sensitivity: 'base', numeric: true });

/** Group accounts by bank; groups and the accounts within them are sorted by name. */
export function groupAccountsByBank(accounts: Account[]): AccountGroup[] {
	const groups = new Map<string, Account[]>();
	for (const a of accounts) {
		const list = groups.get(a.bank);
		if (list) list.push(a);
		else groups.set(a.bank, [a]);
	}
	return [...groups]
		.map(([bank, list]) => ({ bank, accounts: [...list].sort((x, y) => collator.compare(x.name, y.name)) }))
		.sort((x, y) => collator.compare(x.bank, y.bank));
}

export interface ConnectionSplit {
	/** Accounts per bank connection of this user, sorted by name */
	byConnection: Map<number, Account[]>;
	/** No connection, or one that belongs to another user */
	others: Account[];
}

/** Sort the accounts into the given connections and the rest. */
export function splitByConnection(accounts: Account[], connectionIds: number[]): ConnectionSplit {
	const byConnection = new Map<number, Account[]>(connectionIds.map((id) => [id, []]));
	const others: Account[] = [];
	for (const a of accounts) {
		const list = a.bank_connection_id === null ? undefined : byConnection.get(a.bank_connection_id);
		(list ?? others).push(a);
	}
	for (const list of byConnection.values()) list.sort((x, y) => collator.compare(x.name, y.name));
	return { byConnection, others };
}

/** Display names of the users a private account is visible to. */
export function memberNames(account: Pick<Account, 'member_ids'>, users: Pick<User, 'id' | 'display_name'>[]): string[] {
	return users.filter((u) => account.member_ids.includes(u.id)).map((u) => u.display_name);
}
