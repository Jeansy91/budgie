import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { settingsSaver } from '#lib/settings/settingsSaver.ts';

type S = { days: number; on: boolean; count: number };

function setup() {
	let shown: S = { days: 5, on: true, count: 0 };
	const requests: { body: S; ok: (count?: number) => void; fail: () => void }[] = [];
	const failed = vi.fn();
	const saver = settingsSaver<S>({
		keys: ['days', 'on'],
		delay: 600,
		current: () => shown,
		send: (body) =>
			new Promise<S>((resolve, reject) => {
				requests.push({ body, ok: (count = 1) => resolve({ ...body, count }), fail: () => reject(new Error('no')) });
			}),
		saved: (s) => (shown = s),
		failed
	});
	saver.confirm(shown);
	const click = (days: number) => {
		shown.days = days;
		saver.schedule();
	};
	return { saver, requests, failed, click, shown: () => shown };
}

const settle = () => vi.advanceTimersByTimeAsync(0);

describe('settingsSaver', () => {
	beforeEach(() => void vi.useFakeTimers());
	afterEach(() => void vi.useRealTimers());

	it('sends fast clicks as one request', async () => {
		const { requests, click } = setup();
		click(6);
		await vi.advanceTimersByTimeAsync(300);
		click(7);
		await vi.advanceTimersByTimeAsync(599);
		expect(requests).toHaveLength(0);
		await vi.advanceTimersByTimeAsync(1);
		expect(requests.map((r) => r.body.days)).toEqual([7]);
	});

	it('sends nothing when the value is back to the saved one', async () => {
		const { requests, click } = setup();
		click(6);
		click(5);
		await vi.advanceTimersByTimeAsync(600);
		expect(requests).toHaveLength(0);
	});

	it('flushes a pending change at once and cancels the pause', async () => {
		const { saver, requests, click } = setup();
		click(6);
		const done = saver.flush();
		expect(requests).toHaveLength(1);
		expect(saver.pending()).toBe(false);
		requests[0].ok();
		expect(await done).toBe(true);
		await vi.advanceTimersByTimeAsync(600);
		expect(requests).toHaveLength(1);
	});

	it('keeps a click made while a request runs and sends it afterwards', async () => {
		const { requests, click, shown } = setup();
		click(6);
		await vi.advanceTimersByTimeAsync(600);
		click(7);
		await vi.advanceTimersByTimeAsync(600);
		expect(requests).toHaveLength(1);
		requests[0].ok(3);
		await settle();
		expect(shown()).toEqual({ days: 7, on: true, count: 3 });
		expect(requests[1].body.days).toBe(7);
	});

	it('leaves a still pending click to its timer', async () => {
		const { requests, click, shown } = setup();
		click(6);
		await vi.advanceTimersByTimeAsync(600);
		click(7);
		requests[0].ok();
		await settle();
		expect(shown().days).toBe(7);
		expect(requests).toHaveLength(1);
		await vi.advanceTimersByTimeAsync(600);
		expect(requests[1].body.days).toBe(7);
	});

	it('restores the confirmed value after an error', async () => {
		const { saver, requests, click, shown, failed } = setup();
		click(6);
		const done = saver.flush();
		requests[0].fail();
		expect(await done).toBe(false);
		expect(shown().days).toBe(5);
		expect(failed).toHaveBeenCalledOnce();
		expect(saver.unsaved()).toBeNull();
	});

	it('does not undo newer input after an error', async () => {
		const { saver, requests, click, shown } = setup();
		click(6);
		void saver.flush();
		shown().on = false;
		click(7);
		requests[0].fail();
		await settle();
		expect(shown()).toMatchObject({ days: 7, on: false });
		await vi.advanceTimersByTimeAsync(600);
		expect(requests[1].body).toMatchObject({ days: 7, on: false });
	});
});
