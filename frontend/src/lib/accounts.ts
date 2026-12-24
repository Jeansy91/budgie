import type { Account, MerchantAccount, MerchantKind, User } from '#lib/types.ts';

export const MERCHANT_KINDS: MerchantKind[] = ['amazon', 'paypal'];
/** Brand names, the same in every language (the backend uses them as default names) */
export const MERCHANT_NAMES: Record<MerchantKind, string> = { amazon: 'Amazon', paypal: 'PayPal' };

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

export interface MerchantRow {
	kind: MerchantKind;
	/** null: no account of this kind yet, it is created with the first upload */
	merchant: MerchantAccount | null;
}

/** One row per merchant account and one for every kind without an account, grouped by kind. */
export function merchantRows(merchants: MerchantAccount[]): MerchantRow[] {
	return MERCHANT_KINDS.flatMap((kind): MerchantRow[] => {
		const mine = merchants.filter((m) => m.kind === kind);
		return mine.length ? mine.map((merchant) => ({ kind, merchant })) : [{ kind, merchant: null }];
	});
}

/** Proposed name for a further account of a kind, e.g. "Amazon 2". */
export function nextMerchantName(kind: MerchantKind, merchants: MerchantAccount[]): string {
	const base = MERCHANT_NAMES[kind];
	const taken = new Set(merchants.map((m) => m.name.toLowerCase()));
	for (let n = 1; ; n++) {
		const name = n === 1 ? base : `${base} ${n}`;
		if (!taken.has(name.toLowerCase())) return name;
	}
}
