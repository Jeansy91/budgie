import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const goto = vi.fn();
vi.mock('$app/navigation', () => ({ goto: (...args: unknown[]) => goto(...args) }));

import {
	ApiError,
	api,
	createCategory,
	createRule,
	deleteReceipt,
	getBudgetSettings,
	getTransferSettings,
	listAccounts,
	listCategories,
	listConnections,
	listReceipts,
	listRules,
	listTransactions,
	listUsers,
	logoutUser,
	readReceipt,
	receiptFileUrl,
	addPasskey,
	deletePasskey,
	disableTotp,
	enableTotp,
	getPasskeyLoginOptions,
	getPasskeyOptions,
	getSecurity,
	getSetupStatus,
	login,
	loginSecondFactor,
	loginWithPasskey,
	renewRecoveryCodes,
	resetProtection,
	setupTotp,
	removeSplits,
	saveBudgetSettings,
	saveReceiptItems,
	saveSplits,
	saveTransferSettings,
	updateCategory,
	updateConnection,
	updateTransaction,
	uploadReceipt
} from '#lib/api.ts';

const json = (body: unknown, status = 200) =>
	new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

/** Resolves with the ApiError a request rejects with; fails the test if it succeeds. */
const failure = (p: Promise<unknown>) =>
	p.then(
		() => {
			throw new Error('expected the request to fail');
		},
		(e: ApiError) => e
	);

let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
	fetchMock = vi.fn();
	vi.stubGlobal('fetch', fetchMock);
	goto.mockReset();
});
afterEach(() => vi.unstubAllGlobals());

describe('api request building', () => {
	it('sends GET with language header and same-origin credentials', async () => {
		fetchMock.mockResolvedValue(json({ ok: true }));
		await expect(api('/things')).resolves.toEqual({ ok: true });
		const [url, init] = fetchMock.mock.calls[0];
		expect(url).toBe('/api/things');
		expect(init).toMatchObject({ method: 'GET', credentials: 'same-origin', headers: { 'Accept-Language': 'de' } });
		expect(init.body).toBeUndefined();
	});

	it('serializes params and skips empty values', async () => {
		fetchMock.mockResolvedValue(json([]));
		await api('/tx', { params: { q: 'rewe', month: '2026-03', empty: '', no: false, nil: null, undef: undefined, n: 0, yes: true } });
		expect(fetchMock.mock.calls[0][0]).toBe('/api/tx?q=rewe&month=2026-03&n=0&yes=true');
	});

	it('adds no query string when all params are empty', async () => {
		fetchMock.mockResolvedValue(json([]));
		await api('/tx', { params: { a: '' } });
		expect(fetchMock.mock.calls[0][0]).toBe('/api/tx');
	});

	it('sends JSON bodies with content type', async () => {
		fetchMock.mockResolvedValue(json({ id: 1 }));
		await api('/tx', { method: 'POST', body: { a: 1 } });
		const init = fetchMock.mock.calls[0][1];
		expect(init.method).toBe('POST');
		expect(init.body).toBe('{"a":1}');
		expect(init.headers['Content-Type']).toBe('application/json');
	});

	it('passes FormData through without a JSON content type', async () => {
		fetchMock.mockResolvedValue(json({}));
		const form = new FormData();
		await api('/import', { method: 'POST', form });
		const init = fetchMock.mock.calls[0][1];
		expect(init.body).toBe(form);
		expect(init.headers['Content-Type']).toBeUndefined();
	});
});

describe('api responses', () => {
	it('returns undefined for 204', async () => {
		fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
		await expect(api('/x', { method: 'DELETE' })).resolves.toBeUndefined();
	});

	it('throws ApiError with string detail', async () => {
		fetchMock.mockResolvedValue(json({ detail: 'Nope' }, 400));
		const err = await failure(api('/x'));
		expect(err).toBeInstanceOf(ApiError);
		expect(err).toMatchObject({ status: 400, message: 'Nope', code: undefined });
	});

	it('exposes message and code from object detail', async () => {
		fetchMock.mockResolvedValue(json({ detail: { message: 'Locked', code: 'locked' } }, 409));
		await expect(api('/x')).rejects.toMatchObject({ status: 409, message: 'Locked', code: 'locked' });
	});

	it('joins validation messages of 422 responses', async () => {
		fetchMock.mockResolvedValue(
			json(
				{
					detail: [
						{ type: 'missing', loc: ['body', 'name'], msg: 'Field required' },
						{ type: 'other', msg: 'Custom' }
					]
				},
				422
			)
		);
		const err = await failure(api('/x'));
		expect(err.status).toBe(422);
		expect(err.message).toContain('name');
		expect(err.message).toContain('Custom');
	});

	it('falls back to a generic HTTP error for unparsable bodies', async () => {
		fetchMock.mockResolvedValue(new Response('<html>', { status: 502 }));
		const err = await failure(api('/x'));
		expect(err).toBeInstanceOf(ApiError);
		expect(err.status).toBe(502);
		expect(err.message).toContain('502');
	});

	it('redirects to /login on 401 outside /auth/', async () => {
		fetchMock.mockResolvedValue(json({ detail: 'Unauthorized' }, 401));
		await expect(api('/tx')).rejects.toBeInstanceOf(ApiError);
		expect(goto).toHaveBeenCalledWith('/login');
	});

	it('does not redirect on 401 from /auth/ endpoints', async () => {
		fetchMock.mockResolvedValue(json({ detail: 'Bad credentials' }, 401));
		await expect(api('/auth/login', { method: 'POST', body: {} })).rejects.toMatchObject({ message: 'Bad credentials' });
		expect(goto).not.toHaveBeenCalled();
	});
});

describe('split and receipt endpoints', () => {
	it('uses the paths and methods of the API', async () => {
		fetchMock.mockImplementation(async () => json({}));
		await saveSplits(1, [{ category_id: 2, amount: '-1.00', description: '' }]);
		await removeSplits(1);
		await listReceipts(1);
		await uploadReceipt(1, new File(['x'], 'a.pdf'));
		await deleteReceipt(3);
		await saveReceiptItems(3, [{ name: 'a', quantity: null, amount: '-1.00', category_id: 2 }]);
		await readReceipt(3);
		expect(fetchMock.mock.calls.map(([url, init]) => `${init.method} ${url}`)).toEqual([
			'PUT /api/transactions/1/splits',
			'DELETE /api/transactions/1/splits',
			'GET /api/transactions/1/receipts',
			'POST /api/transactions/1/receipts',
			'DELETE /api/receipts/3',
			'PUT /api/receipts/3/items',
			'POST /api/receipts/3/read'
		]);
		expect(fetchMock.mock.calls[3][1].body.get('file').name).toBe('a.pdf');
		expect(receiptFileUrl(3)).toBe('/api/receipts/3/file');
	});
});

describe('shared endpoints', () => {
	it('uses the paths, methods and bodies of the API', async () => {
		fetchMock.mockImplementation(async () => json({}));
		await listTransactions({ q: 'rewe', limit: 1 });
		await updateTransaction(1, { category_id: null });
		await listCategories();
		await createCategory({ name: 'a', parent_id: 2 });
		await updateCategory(2, { parent_id: null });
		await listRules();
		await createRule({ field: 'payee', match_type: 'contains', pattern: 'a', category_id: 2 }, { apply: 'false' });
		await listAccounts();
		await listUsers();
		await listConnections();
		await updateConnection(4, { reset_tan_mechanism: true });
		await logoutUser();
		await getBudgetSettings();
		await getTransferSettings();
		await saveTransferSettings({ auto_detect: true, extra_accounts: [] });
		expect(fetchMock.mock.calls.map(([url, init]) => [`${init.method} ${url}`, init.body])).toEqual([
			['GET /api/transactions?q=rewe&limit=1', undefined],
			['PATCH /api/transactions/1', '{"category_id":null}'],
			['GET /api/categories', undefined],
			['POST /api/categories', '{"name":"a","parent_id":2}'],
			['PATCH /api/categories/2', '{"parent_id":null}'],
			['GET /api/rules', undefined],
			['POST /api/rules?apply=false', '{"field":"payee","match_type":"contains","pattern":"a","category_id":2}'],
			['GET /api/accounts', undefined],
			['GET /api/users', undefined],
			['GET /api/fints/connections', undefined],
			['PATCH /api/fints/connections/4', '{"reset_tan_mechanism":true}'],
			['POST /api/auth/logout', undefined],
			['GET /api/budget-month/settings', undefined],
			['GET /api/transfers/settings', undefined],
			['PUT /api/transfers/settings', '{"auto_detect":true,"extra_accounts":[]}']
		]);
	});

	it('keeps the budget settings request alive only when asked', async () => {
		fetchMock.mockImplementation(async () => json({}));
		const settings = {
			salary_shift_enabled: true,
			salary_shift_days: 3,
			salary_category_ids: [],
			salary_payees: [],
			salary_auto_detect: true
		};
		await saveBudgetSettings(settings);
		await saveBudgetSettings(settings, { keepalive: true });
		expect(fetchMock.mock.calls.map(([url, init]) => [`${init.method} ${url}`, init.keepalive])).toEqual([
			['PUT /api/budget-month/settings', undefined],
			['PUT /api/budget-month/settings', true]
		]);
		expect(fetchMock.mock.calls[0][1].body).toBe(JSON.stringify(settings));
	});
});

describe('sign-in protection', () => {
	const credential = { id: 'abc' } as never;

	it.each([
		['GET', '/api/auth/setup', () => getSetupStatus(), undefined],
		['POST', '/api/auth/login', () => login('anna', 'pw'), { username: 'anna', password: 'pw' }],
		['POST', '/api/auth/login/second-factor', () => loginSecondFactor('123456'), { code: '123456' }],
		['POST', '/api/auth/passkey/login/options', () => getPasskeyLoginOptions(), undefined],
		['POST', '/api/auth/passkey/login', () => loginWithPasskey(credential), { credential }],
		['GET', '/api/auth/security', () => getSecurity(), undefined],
		['POST', '/api/auth/totp/setup', () => setupTotp('pw'), { password: 'pw' }],
		['POST', '/api/auth/totp/enable', () => enableTotp('123456'), { code: '123456' }],
		['POST', '/api/auth/totp/disable', () => disableTotp('pw'), { password: 'pw' }],
		['POST', '/api/auth/recovery-codes', () => renewRecoveryCodes('pw'), { password: 'pw' }],
		['POST', '/api/auth/passkeys/options', () => getPasskeyOptions('pw'), { password: 'pw' }],
		['POST', '/api/auth/passkeys', () => addPasskey('Mac', credential), { name: 'Mac', credential }],
		['DELETE', '/api/auth/passkeys/3', () => deletePasskey(3), undefined],
		['DELETE', '/api/users/2/protection', () => resetProtection(2), undefined]
	] as const)('%s %s', async (method, path, call, body) => {
		fetchMock.mockResolvedValue(json({}));
		await call();
		const [url, init] = fetchMock.mock.calls[0];
		expect(url).toBe(path);
		expect(init.method).toBe(method);
		expect(init.body && JSON.parse(init.body)).toEqual(body);
	});
});
