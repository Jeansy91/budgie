import { t } from '#lib/i18n/index.svelte.ts';
import type { BudgetSettings, Category } from '#lib/types.ts';

/** What counts as salary in one line, e.g. "Gehalt · 1 Auftraggeber" */
export function salarySummary(settings: BudgetSettings, categories: Category[]) {
	const ids = settings.salary_category_ids;
	const payers = settings.salary_payees.length;
	const byId = new Map(categories.flatMap((c) => [c, ...c.children]).map((c) => [c.id, c.name]));
	const names = ids.map((id) => byId.get(id));
	const parts: string[] = [];
	// Names while they are few and known, otherwise how many there are
	if (names.length && names.length <= 2 && names.every(Boolean)) parts.push(names.join(', '));
	else if (ids.length) parts.push(t('settingsPage.categoryCount', { count: ids.length }));
	if (payers) parts.push(t('settingsPage.payerCount', { count: payers }));
	return parts.join(' · ') || t('settingsPage.none');
}
