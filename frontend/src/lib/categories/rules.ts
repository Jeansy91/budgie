/** Categorization rules: the choices of a rule, their labels and the matching. */
import { t } from '#lib/i18n/index.svelte.ts';
import type { Rule, Transaction } from '#lib/types.ts';

export const RULE_FIELDS = ['payee', 'recipient', 'sender', 'purpose', 'any'] as const satisfies readonly Rule['field'][];
export const RULE_MATCHES = ['contains', 'equals', 'starts_with', 'regex'] as const satisfies readonly Rule['match_type'][];

export const fieldLabel = (field: Rule['field']) => t(`rules.field.${field}`);
export const matchLabel = (match: Rule['match_type']) => t(`rules.match.${match}`);

// Call these inside `$derived`, so that the labels follow the UI language
export const fieldOptions = () => RULE_FIELDS.map((value) => ({ value, label: fieldLabel(value) }));
export const matchOptions = () => RULE_MATCHES.map((value) => ({ value, label: matchLabel(value) }));

/** The texts of the transaction a rule on this field looks at */
function texts(field: Rule['field'], tx: Pick<Transaction, 'payee' | 'purpose' | 'amount'>): string[] {
	const amount = Number(tx.amount);
	// Counterparty of outgoing transactions only
	if (field === 'recipient') return amount < 0 ? [tx.payee] : [];
	// Counterparty of incoming transactions only
	if (field === 'sender') return amount > 0 ? [tx.payee] : [];
	if (field === 'payee') return [tx.payee];
	if (field === 'purpose') return [tx.purpose];
	return [tx.payee, tx.purpose];
}

// Like casefold() in the backend, "ß" and "ẞ" equal "ss"
const normalizeText = (s: string) => s.split(/\s+/).filter(Boolean).join(' ').toLocaleLowerCase('de').replaceAll('ß', 'ss');

/**
 * Same matching as the backend (app/rules.py), for a live hint.
 * Both sides run the cases in backend/tests/data/rule_cases.json.
 */
export function ruleMatches(
	rule: Pick<Rule, 'field' | 'match_type' | 'pattern'>,
	tx: Pick<Transaction, 'payee' | 'purpose' | 'amount'>
): boolean {
	const pattern = rule.pattern.trim();
	if (!pattern) return false;
	return texts(rule.field, tx).some((text) => {
		if (rule.match_type === 'regex') {
			try {
				return new RegExp(pattern, 'i').test(text);
			} catch {
				return false;
			}
		}
		const a = normalizeText(text);
		const b = normalizeText(pattern);
		if (rule.match_type === 'contains') return a.includes(b);
		if (rule.match_type === 'equals') return a === b;
		return a.startsWith(b);
	});
}
