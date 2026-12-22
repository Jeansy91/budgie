/** Parsing of amounts typed by hand, German ("1.234,56") or English ("1,234.56"). */

const MAX_INTEGER_DIGITS = 10;

/** Digits, optionally grouped in threes with the given separator. A group never starts with 0 ("0.500" is not 500). */
function integerDigits(text: string, grouping: '.' | ','): string | null {
	if (/^\d+$/.test(text)) return text;
	const groups = text.split(grouping);
	const wellFormed = /^[1-9]\d{0,2}$/.test(groups[0]) && groups.slice(1).every((g) => /^\d{3}$/.test(g));
	return wellFormed ? groups.join('') : null;
}

/**
 * Normalized positive amount with exactly two decimals ("1234.50"), computed on the text only (no floats).
 * null for empty, zero, negative or malformed input, more than two decimals or more than ten integer digits.
 * A single separator followed by exactly three digits ("1.234", "1,234") separates thousands.
 */
export function parseAmount(text: string): string | null {
	const value = text.trim();
	if (!/^\d[\d.,]*$/.test(value)) return null;

	const last = Math.max(value.lastIndexOf('.'), value.lastIndexOf(','));
	let whole = value;
	let decimals = '';
	let grouping: '.' | ',' = '.';
	if (last >= 0) {
		const separator = value[last] as '.' | ',';
		const other = separator === '.' ? ',' : '.';
		const tail = value.slice(last + 1);
		const repeated = value.indexOf(separator) !== last;
		if (value.includes(other) || (!repeated && tail.length !== 3)) {
			// The last separator is the decimal one, so it must not occur twice
			if (repeated || !/^\d{1,2}$/.test(tail)) return null;
			whole = value.slice(0, last);
			decimals = tail;
			grouping = other;
		} else {
			grouping = separator;
		}
	}

	const digits = integerDigits(whole, grouping)?.replace(/^0+(?=\d)/, '');
	if (digits === undefined || digits.length > MAX_INTEGER_DIGITS) return null;
	const result = `${digits}.${decimals.padEnd(2, '0')}`;
	return /[1-9]/.test(result) ? result : null;
}
