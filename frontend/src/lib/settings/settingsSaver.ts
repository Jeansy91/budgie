/**
 * Saves the settings edited directly on a page: at once or after a pause, one
 * request at a time, without a response ever undoing newer input.
 */
export function settingsSaver<T extends object>(options: {
	/** The fields the page edits */
	keys: (keyof T)[];
	delay: number;
	/** The settings as shown on the page */
	current: () => T | null;
	send: (settings: T) => Promise<T>;
	/** The server response, with input made while the request ran kept on top */
	saved: (settings: T) => void;
	failed: (error: unknown) => void;
}) {
	const { keys, delay, current, send, saved, failed } = options;
	let confirmed: T | null = null;
	let timer: ReturnType<typeof setTimeout> | undefined;
	let running: Promise<boolean> | null = null;

	const unsaved = () => {
		const now = current();
		return now && confirmed && keys.some((k) => now[k] !== confirmed![k]) ? now : null;
	};
	const cancel = () => {
		clearTimeout(timer);
		timer = undefined;
	};

	/** Sends until the server has what the page shows, or a new pause has started */
	async function run() {
		let ok = true;
		while (!timer && unsaved()) {
			const sent = { ...current()! };
			try {
				const response: T = await send(sent);
				confirmed = { ...response };
				const next: T = { ...response };
				for (const k of keys) if (current()![k] !== sent[k]) next[k] = current()![k];
				saved(next);
				ok = true;
			} catch (e) {
				// Back to what the server has, except for values changed in the meantime
				for (const k of keys) if (current()![k] === sent[k]) current()![k] = confirmed![k];
				failed(e);
				ok = false;
			}
		}
		return ok;
	}

	/** Saves now; resolves to false if the last request failed */
	function flush() {
		cancel();
		running ??= run().finally(() => (running = null));
		return running;
	}

	return {
		/** The settings the server has, after loading or saving them elsewhere */
		confirm(settings: T) {
			cancel();
			confirmed = { ...settings };
		},
		/** Saves after a pause; each call starts the pause again */
		schedule() {
			cancel();
			timer = setTimeout(flush, delay);
		},
		flush,
		/** Whether a pause is running */
		pending: () => timer !== undefined,
		unsaved
	};
}
