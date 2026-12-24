import { describe, expect, it } from 'vitest';
import { groupAccountsByBank, memberNames, merchantRows, nextMerchantName, splitByConnection } from '#lib/accounts/accounts.ts';
import type { Account, MerchantAccount, MerchantKind } from '#lib/types.ts';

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

const merchant = (id: number, kind: MerchantKind, name: string): MerchantAccount => ({
	id,
	kind,
	name,
	match_pattern: kind,
	orders_count: 0,
	linked_count: 0,
	suggested_count: 0,
	last_import_at: null,
	first_order_date: null,
	last_order_date: null
});

describe('merchantRows', () => {
	it('has a placeholder row for every kind without an account', () => {
		expect(merchantRows([]).map((r) => [r.kind, r.merchant])).toEqual([
			['amazon', null],
			['paypal', null]
		]);
	});

	it('has one row per account, grouped by kind', () => {
		const rows = merchantRows([merchant(1, 'paypal', 'PayPal'), merchant(2, 'amazon', 'Amazon'), merchant(3, 'amazon', 'Amazon 2')]);
		expect(rows.map((r) => r.merchant?.id)).toEqual([2, 3, 1]);
	});
});

describe('nextMerchantName', () => {
	it('counts up until the name is free', () => {
		expect(nextMerchantName('amazon', [])).toBe('Amazon');
		expect(nextMerchantName('amazon', [merchant(1, 'amazon', 'amazon'), merchant(2, 'amazon', 'Amazon 2')])).toBe('Amazon 3');
	});
});
