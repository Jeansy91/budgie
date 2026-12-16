<script lang="ts">
	import { api } from '#lib/api.ts';
	import { PageHeader } from '#lib/ui/index.ts';
	import { dateTime, percent } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import { loadNavCounts } from '#lib/navCounts.svelte.ts';
	import type { AiStatus } from '#lib/types.ts';
	import { onDestroy } from 'svelte';

	let error = $state('');
	let notice = $state('');
	let ai = $state<AiStatus | null>(null);
	let aiBusy = $state(false);
	let poll: ReturnType<typeof setTimeout> | undefined;
	const pct = percent;
	const when = dateTime;

	async function loadAi() {
		clearTimeout(poll);
		try {
			ai = await api<AiStatus>('/ai/status');
		} catch (e) {
			error = (e as Error).message;
		}
		// Keep polling progress while the language model works in the background
		if (ai?.llm.running) poll = setTimeout(loadAi, 4000);
	}
	loadAi();
	onDestroy(() => clearTimeout(poll));

	async function aiAction<R = unknown>(path: string, ok: (r: R) => string) {
		aiBusy = true;
		try {
			const r = await api<R>(path, { method: 'POST', body: path.endsWith('recategorize') ? { use_llm: true } : undefined });
			notice = ok(r);
			error = '';
		} catch (e) {
			error = (e as Error).message;
			notice = '';
		}
		aiBusy = false;
		await Promise.all([loadAi(), loadNavCounts()]);
	}
	const train = () => aiAction('/ai/train', () => t('ai.trained'));
	const recategorize = () =>
		aiAction('/ai/recategorize', (r: { assigned: number; suggested: number; llm_queued: number }) =>
			r.llm_queued
				? t('ai.recategorizedLlm', { assigned: r.assigned, suggested: r.suggested, queued: r.llm_queued })
				: t('ai.recategorized', { assigned: r.assigned, suggested: r.suggested })
		);
</script>

<svelte:head><title>{t('ai.title')} · Budgie</title></svelte:head>

<PageHeader
	title={t('ai.title')}
	backHref="/settings"
	backLabel={t('nav.settings')}
	subtitle={ai?.enabled ? t('ai.intro', { threshold: pct(ai.auto_threshold) }) : ''}
/>
{#if error}<div class="error">{error}</div>{/if}
{#if notice}<div class="ok">{notice}</div>{/if}

{#if ai}
	<section class="card narrow">
		{#if !ai.enabled}
			<p class="muted">{t('ai.disabled')} (BUDGIE_AI_ENABLED=false).</p>
		{:else}
			<div class="stats">
				<div>
					<span class="label">{t('ai.learnedFrom')}</span>
					<strong>{ai.model ? ai.model.samples : 0}</strong>
					<span class="small muted">
						{t('ai.ownTransactions')}{#if ai.model}{t('ai.manualShare', { count: ai.model.corrections })}{/if}
					</span>
				</div>
				<div>
					<span class="label">{t('ai.accuracy')}</span>
					<strong>{ai.model?.accuracy != null ? pct(ai.model.accuracy) : '–'}</strong>
					<span class="small muted">{ai.model?.accuracy != null ? t('ai.accuracyHint') : t('ai.accuracyLater')}</span>
				</div>
				<a class="stat-link" href="/transactions?ai_review=1">
					<span class="label">{t('ai.toReview')}</span>
					<strong>{ai.ai_categorized + ai.suggestions}</strong>
					<span class="small muted">{t('ai.toReviewHint', { assigned: ai.ai_categorized, suggestions: ai.suggestions })}</span>
				</a>
				<a class="stat-link" href="/transactions?uncategorized=1">
					<span class="label">{t('ai.uncategorized')}</span>
					<strong>{ai.uncategorized}</strong>
					<span class="small muted">{t('ai.transactions', { count: ai.uncategorized })}</span>
				</a>
			</div>
			<p class="small muted">
				{#if ai.model}{t('ai.lastTrained', { when: when(ai.model.trained_at) })}{:else}{t('ai.notTrained')}{/if}
			</p>

			<div class="llm">
				<span class="dot" class:on={ai.llm.configured && ai.llm.model_available} class:off={ai.llm.configured && !ai.llm.model_available}
				></span>
				<div>
					<strong>{t('ai.llmTitle')}</strong>
					{#if !ai.llm.configured}
						<div class="small muted">{t('ai.llmOff')}</div>
					{:else if ai.llm.error}
						<div class="small warn-text">{ai.llm.error}</div>
					{:else}
						<div class="small muted">{t('ai.llmReady', { model: ai.llm.model })}</div>
					{/if}
					{#if ai.llm.running}
						<div class="small">{t('ai.llmRunning', { done: ai.llm.done, total: ai.llm.total })}</div>
					{/if}
				</div>
			</div>

			<div class="row">
				<button class="secondary" onclick={train} disabled={aiBusy}>{t('ai.train')}</button>
				<button class="secondary" onclick={recategorize} disabled={aiBusy}>{t('ai.recategorize')}</button>
			</div>
		{/if}
	</section>
{/if}

<style>
	.narrow {
		max-width: 56rem;
	}
	.stats {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(min(170px, 100%), 1fr));
		gap: 0.75rem;
		margin: 0 0 0.5rem;
	}
	.stats > * {
		display: grid;
		align-content: start;
		gap: 0.15rem;
		padding: 0.85rem 1rem;
		border-radius: var(--radius-sm);
		background: var(--surface-2);
		color: inherit;
		text-decoration: none;
	}
	.stats strong {
		font-size: 1.5rem;
	}
	.stat-link:hover {
		background: var(--surface-3);
	}
	.label {
		font-size: 0.75rem;
		font-weight: 600;
		text-transform: uppercase;
		letter-spacing: 0.04em;
		color: var(--muted);
	}
	.llm {
		display: flex;
		gap: 0.75rem;
		align-items: flex-start;
		margin: 1rem 0;
		padding: 0.85rem 1rem;
		border: 1px solid var(--border);
		border-radius: var(--radius-sm);
	}
	.llm > div {
		flex: 1;
		min-width: 0;
		/* Error messages from the model server contain long URLs */
		overflow-wrap: anywhere;
	}
	.llm .dot {
		flex: none;
		width: 0.7rem;
		height: 0.7rem;
		margin-top: 0.35rem;
		border-radius: 999px;
		background: var(--faint);
	}
	.llm .dot.on {
		background: var(--accent);
	}
	.llm .dot.off {
		background: var(--warn);
	}
	.warn-text {
		color: var(--warn);
	}
</style>
