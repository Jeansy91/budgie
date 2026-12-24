import { readFileSync } from 'node:fs';
import { afterEach, describe, expect, it } from 'vitest';
import { fieldOptions, matchOptions, ruleMatches } from '#lib/categories/rules.ts';
import { setLocale } from '#lib/i18n/index.svelte.ts';

// The same cases run in the backend (tests/test_rules.py)
const cases: {
	name: string;
	rule: Parameters<typeof ruleMatches>[0];
	tx: Parameters<typeof ruleMatches>[1];
	expected: boolean;
}[] = JSON.parse(readFileSync(new URL('../../../../backend/tests/data/rule_cases.json', import.meta.url), 'utf-8'));

describe('ruleMatches', () => {
	it.each(cases)('matches like the backend: $name', ({ rule, tx, expected }) => {
		expect(ruleMatches(rule, tx)).toBe(expected);
	});
});

describe('rule options', () => {
	afterEach(() => setLocale('de'));

	it('lists all fields and match types', () => {
		expect(fieldOptions().map((o) => o.value)).toEqual(['payee', 'recipient', 'sender', 'purpose', 'any']);
		expect(matchOptions().map((o) => o.value)).toEqual(['contains', 'equals', 'starts_with', 'regex']);
	});

	it('labels them in the current language', () => {
		setLocale('de');
		const german = [...fieldOptions(), ...matchOptions()].map((o) => o.label);
		setLocale('en');
		const english = [...fieldOptions(), ...matchOptions()].map((o) => o.label);
		expect(english).not.toEqual(german);
		expect([...german, ...english].filter((label) => label.startsWith('rules.'))).toEqual([]);
	});
});
