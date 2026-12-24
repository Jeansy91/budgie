import { describe, expect, it } from 'vitest';
import { salarySummary } from '#lib/settings/settingsSummary.ts';
import type { BudgetSettings, Category } from '#lib/types.ts';

const settings = (ids: number[], payees: string[] = []) => ({ salary_category_ids: ids, salary_payees: payees }) as BudgetSettings;
const categories = [
	{
		id: 1,
		name: 'Income',
		children: [
			{ id: 11, name: 'Salary', children: [] },
			{ id: 12, name: 'Pension', children: [] },
			{ id: 13, name: 'Other', children: [] }
		]
	}
] as unknown as Category[];

describe('salarySummary', () => {
	it('names up to two categories and counts the payers', () => {
		expect(salarySummary(settings([11], ['A']), categories)).toBe('Salary · 1 Auftraggeber');
		expect(salarySummary(settings([11, 12]), categories)).toBe('Salary, Pension');
	});

	it('counts more than two categories', () => {
		expect(salarySummary(settings([11, 12, 13], ['A', 'B']), categories)).toBe('3 Kategorien · 2 Auftraggeber');
	});

	it('counts the categories when their names are not loaded', () => {
		expect(salarySummary(settings([11]), [])).toBe('1 Kategorie');
	});

	it('says when nothing is chosen', () => {
		expect(salarySummary(settings([]), categories)).toBe('Keine');
	});
});
