import { describe, expect, it } from 'vitest';
import { groupAccountsByBank, memberNames, splitByConnection } from '#lib/accounts/accounts.ts';
import type { Account } from '#lib/types.ts';

const acc = (id: number, name: string, bank: string): Account => ({
	id,
	name,
	bank,
	iban: null,
	currency: 'EUR',
	shared: true,
	member_ids: [],
	balance: null,
	transaction_count: 0,
	bank_connection_id: null,
	is_cash: false
});

describe('groupAccountsByBank', () => {
	it('groups by bank and sorts groups and accounts by name', () => {
		const groups = groupAccountsByBank([
			acc(1, 'Tagesgeld', 'ING'),
			acc(2, 'Giro', 'DKB'),
			acc(3, 'Girokonto', 'ING'),
			acc(4, 'Depot', 'ING')
		]);
		expect(groups.map((g) => g.bank)).toEqual(['DKB', 'ING']);
		expect(groups[1].accounts.map((a) => a.name)).toEqual(['Depot', 'Girokonto', 'Tagesgeld']);
	});

	it('returns an empty list for no accounts and does not mutate the input', () => {
		expect(groupAccountsByBank([])).toEqual([]);
		const input = [acc(1, 'b', 'X'), acc(2, 'a', 'X')];
		groupAccountsByBank(input);
		expect(input.map((a) => a.id)).toEqual([1, 2]);
	});
});

describe('splitByConnection', () => {
	const linked = (id: number, name: string, connection: number | null) => ({ ...acc(id, name, 'ING'), bank_connection_id: connection });

	it('assigns accounts to the listed connections and keeps the rest', () => {
		const { byConnection, others } = splitByConnection(
			[linked(1, 'b', 7), linked(2, 'a', 7), linked(3, 'csv', null), linked(4, 'foreign', 99)],
			[7, 8]
		);
		expect(byConnection.get(7)?.map((a) => a.name)).toEqual(['a', 'b']);
		expect(byConnection.get(8)).toEqual([]);
		expect(others.map((a) => a.name)).toEqual(['csv', 'foreign']);
	});
});

describe('memberNames', () => {
	it('lists the members of a private account', () => {
		const users = [
			{ id: 1, display_name: 'Alex' },
			{ id: 2, display_name: 'Sam' }
		];
		expect(memberNames({ member_ids: [2] }, users)).toEqual(['Sam']);
		expect(memberNames({ member_ids: [] }, users)).toEqual([]);
	});
});
