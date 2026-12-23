<script lang="ts">
	import { onDestroy } from 'svelte';
	import { api } from '#lib/api.ts';
	import { dateTime, percent } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import { loadNavCounts } from '#lib/navCounts.svelte.ts';
	import type { AiStatus, Rule } from '#lib/types.ts';
	import WandSparkles from '@lucide/svelte/icons/wand-sparkles';

	let error = $state('');
	let notice = $state('');
	let ai = $state<AiStatus | null>(null);
	let activeRules = $state<number | null>(null);
	let busy = $state(false);
	let poll: ReturnType<typeof setTimeout> | undefined;
	let destroyed = false;

	async function loadAi() {
		clearTimeout(poll);
		try {
			ai = await api<AiStatus>('/ai/status');
		} catch (e) {
			error = (e as Error).message;
		}
		// Keep polling progress while the language model works in the background
		if (ai?.llm.running && !destroyed) poll = setTimeout(loadAi, 4000);
	}
	loadAi();
	api<Rule[]>('/rules')
		.then((rules) => (activeRules = rules.filter((r) => r.active).length))
		.catch((e) => (error = e.message));
	onDestroy(() => {
		destroyed = true;
		clearTimeout(poll);
	});

	async function aiAction<R = unknown>(path: string, ok: (r: R) => string) {
		busy = true;
		try {
			const r = await api<R>(path, { method: 'POST', body: path.endsWith('recategorize') ? { use_llm: true } : undefined });
			notice = ok(r);
			error = '';
		} catch (e) {
			error = (e as Error).message;
			notice = '';
		}
		busy = false;
		await Promise.all([loadAi(), loadNavCounts()]);
	}
	const train = () => aiAction('/ai/train', () => t('ai.trained'));
	const recategorize = () =>
		aiAction('/ai/recategorize', (r: { assigned: number; suggested: number; llm_queued: number }) =>
			r.llm_queued
				? t('ai.recategorizedLlm', { assigned: r.assigned, suggested: r.suggested, queued: r.llm_queued })
				: t('ai.recategorized', { assigned: r.assigned, suggested: r.suggested })
		);

	let learned = $derived.by(() => {
		if (!ai?.model) return t('ai.notTrained');
		const accuracy =
			ai.model.accuracy != null ? t('automation.accuracy', { value: percent(ai.model.accuracy) }) : t('automation.accuracyLater');
		return `${t('automation.learned', { count: ai.model.samples })}, ${accuracy}`;
	});

	/** State of the optional language model */
	let llm = $derived.by((): 'off' | 'error' | 'running' | 'ready' | null => {
		if (!ai) return null;
		if (!ai.llm.configured) return 'off';
		if (ai.llm.running) return 'running';
		return ai.llm.error || !ai.llm.model_available ? 'error' : 'ready';
	});
</script>

<svelte:head><title>{t('automation.tab')} · Budgie</title></svelte:head>

<div class="automation">
	{#if error}<div class="error">{error}</div>{/if}
	{#if notice}<div class="ok" role="status">{notice}</div>{/if}

	<section aria-labelledby="steps-title">
		<h2 id="steps-title">{t('automation.title')}</h2>
		<p class="muted hint">{t('automation.hint')}</p>

		<ol class="card steps">
			<li>
				<span class="num" aria-hidden="true">1</span>
				<div class="text">
					<strong>{t('automation.rules')}</strong>
					<span class="muted small">{activeRules === null ? '–' : t('automation.activeRules', { count: activeRules })}</span>
				</div>
				<a class="action link" href="/categories/rules">{t('automation.showRules')}</a>
			</li>
			<li>
				<span class="num" aria-hidden="true">2</span>
				<div class="text">
					<strong>{t('automation.model')}</strong>
					{#if !ai}
						<span class="muted small">–</span>
					{:else if !ai.enabled}
						<span class="muted small">{t('automation.aiDisabled')}</span>
					{:else}
						<span class="muted small">{learned}</span>
						{#if ai.model}
							<span class="muted small">{t('ai.lastTrained', { when: dateTime(ai.model.trained_at) })}</span>
						{/if}
					{/if}
				</div>
				{#if ai?.enabled}
					<button class="action secondary" onclick={train} disabled={busy}>{t('automation.train')}</button>
				{:else if ai}
					<span class="action badge">{t('ai.disabled')}</span>
				{/if}
			</li>
			<li>
				<span class="num" aria-hidden="true">3</span>
				<div class="text">
					<strong>{t('automation.llm')}</strong>
					{#if !ai}
						<span class="muted small">–</span>
					{:else}
						<span class="muted small">{t('automation.llmHelps')}</span>
						{#if !ai.enabled}
							<!-- nothing to say: the switched off AI is named one row above -->
						{:else if llm === 'off'}
							<span class="muted small">{t('ai.llmOff')}</span>
						{:else if ai.llm.error}
							<span class="small warn-text">{ai.llm.error}</span>
						{:else}
							<span class="muted small">{t('ai.llmReady', { model: ai.llm.model })}</span>
						{/if}
						{#if ai.enabled && llm === 'running'}
							<span class="small" role="status">{t('ai.llmRunning', { done: ai.llm.done, total: ai.llm.total })}</span>
							<progress value={ai.llm.done} max={ai.llm.total || 1} aria-label={t('automation.llm')}></progress>
						{/if}
					{/if}
				</div>
				{#if ai}
					{#if !ai.enabled || llm === 'off'}
						<span class="action badge">{t('automation.state.off')}</span>
					{:else if llm === 'error'}
						<span class="action badge warn-badge">{t('automation.state.error')}</span>
					{:else}
						<span class="action badge accent">{t(llm === 'running' ? 'automation.state.running' : 'automation.state.ready')}</span>
					{/if}
				{/if}
			</li>
		</ol>
		<p class="muted small note">{t('automation.transfersFirst')}</p>
		{#if ai?.enabled}
			<p class="muted small privacy">{t('ai.intro', { threshold: percent(ai.auto_threshold) })}</p>
		{/if}
	</section>

	{#if ai?.enabled}
		<section class="card sort">
			<div class="text">
				<h2>{t('automation.sortTitle')}</h2>
				<p class="muted small">{t('automation.sortHint')}</p>
				<a class="small" href="/transactions/review">{t('automation.open', { count: ai.uncategorized })}</a>
			</div>
			<button onclick={recategorize} disabled={busy}><WandSparkles size={17} /> {t('automation.sort')}</button>
		</section>
	{/if}
</div>

<style>
	.automation {
		max-width: 60rem;
	}
	h2 {
		margin: 0;
		font-size: 1.1rem;
	}
	.hint {
		margin: 0.15rem 0 0.75rem;
	}
	.steps {
		list-style: none;
		padding: 0;
		margin: 0;
	}
	li {
		display: grid;
		grid-template-columns: auto minmax(0, 1fr) auto;
		align-items: center;
		gap: 0.25rem 0.9rem;
		padding: 1rem 1.25rem;
	}
	li + li {
		border-top: 1px solid var(--border);
	}
	.num {
		display: grid;
		place-items: center;
		width: 2rem;
		height: 2rem;
		border-radius: 999px;
		background: var(--accent-soft);
		color: var(--accent-strong);
		font-weight: 700;
		font-size: 0.9rem;
	}
	.text {
		display: flex;
		flex-direction: column;
		align-items: flex-start;
		gap: 0.1rem;
		min-width: 0;
		/* Error messages from the model server contain long URLs */
		overflow-wrap: anywhere;
	}
	.action {
		justify-self: end;
	}
	.link {
		display: inline-flex;
		align-items: center;
		min-height: 2.75rem;
		font-weight: 600;
		font-size: 0.92rem;
		text-decoration: none;
	}
	.link:hover {
		text-decoration: underline;
	}
	button {
		min-height: 2.75rem;
		white-space: nowrap;
	}
	.warn-text {
		color: var(--warn);
	}
	.warn-badge {
		background: var(--warn-soft);
		color: var(--warn);
	}
	progress {
		appearance: none;
		width: min(16rem, 100%);
		height: 0.4rem;
		margin-top: 0.2rem;
		border: 0;
		border-radius: 999px;
		overflow: hidden;
		background: var(--surface-3);
	}
	progress::-webkit-progress-bar {
		background: var(--surface-3);
	}
	progress::-webkit-progress-value {
		background: var(--accent);
	}
	progress::-moz-progress-bar {
		background: var(--accent);
	}
	.note {
		margin: 0.75rem 0 0;
		max-width: 46rem;
	}
	.privacy {
		margin: 0.35rem 0 0;
		max-width: 46rem;
	}
	.sort {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 0.75rem 1rem;
		margin-top: 1.5rem;
	}
	.sort .text {
		flex: 1 1 16rem;
	}
	.sort h2 {
		font-size: 1rem;
	}
	.sort p {
		margin: 0.15rem 0;
	}
	.sort a {
		text-decoration: none;
	}
	.sort a:hover {
		text-decoration: underline;
	}
	/* Phones: the action moves below the description */
	@media (max-width: 640px) {
		li {
			grid-template-columns: auto minmax(0, 1fr);
			padding: 0.9rem 1rem;
			align-items: start;
		}
		.action {
			grid-column: 2;
			justify-self: start;
		}
		.badge {
			margin-top: 0.25rem;
		}
		.sort button {
			width: 100%;
		}
	}
</style>
