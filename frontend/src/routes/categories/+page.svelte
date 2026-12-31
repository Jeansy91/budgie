<script lang="ts">
	import { tick } from 'svelte';
	import { api, createCategory, getBudgets, listCategories, updateCategory } from '#lib/api.ts';
	import { findCategory, mergeOptions, moveOptions } from '#lib/categories/categories.ts';
	import CategoryDialog from '#lib/categories/CategoryDialog.svelte';
	import type { BudgetPeriod, Category, Kind } from '#lib/types.ts';
	import { colorFor } from '#lib/colors.ts';
	import { currentMonth } from '#lib/format.ts';
	import { ActionMenu, RadioGroup, Select, type MenuItem } from '#lib/ui/index.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import Plus from '@lucide/svelte/icons/plus';
	import Ellipsis from '@lucide/svelte/icons/ellipsis';

	let categories = $state<Category[]>([]);
	let error = $state('');
	// Categories with a budget this month, for the hints when a change affects it
	let budgeted = $state<ReadonlyMap<number, BudgetPeriod>>(new Map());
	let notice = $state('');
	let newMain = $state('');
	let newMainKind = $state<Kind>('expense');
	let newSub = $state<Record<number, string>>({});

	let kindOptions = $derived(
		(['expense', 'income', 'transfer'] as const).map((value) => ({ value: value as Kind, label: t(`categories.kind.${value}`) }))
	);

	async function run(fn: () => Promise<unknown>) {
		notice = '';
		try {
			await fn();
			error = '';
		} catch (e) {
			error = (e as Error).message;
		}
		categories = await listCategories();
		// Only used for hints: the page works without them
		budgeted = await getBudgets(currentMonth())
			.then((d) => new Map(d.budgets.map((b) => [b.category_id, b.period])))
			.catch(() => new Map<number, BudgetPeriod>());
	}
	run(async () => {});

	const addMain = () =>
		run(async () => {
			await createCategory({ name: newMain, kind: newMainKind });
			newMain = '';
		});
	const addSub = (parent: Category) =>
		run(async () => {
			await createCategory({ name: newSub[parent.id], parent_id: parent.id });
			newSub[parent.id] = '';
		});
	const rename = (c: Category) => {
		const name = prompt(t('categories.newName'), c.name);
		if (name && name !== c.name) run(() => updateCategory(c.id, { name }));
	};
	async function setKind(c: Category, kind: Kind) {
		const affected = kind !== 'expense' && [c, ...c.children].some((x) => budgeted.has(x.id));
		await run(() => updateCategory(c.id, { kind }));
		if (affected && !error) notice = t('categories.budgetIgnored');
	}
	const remove = (c: Category) => {
		const key = c.children?.length ? 'categories.confirmDeleteMain' : 'categories.confirmDelete';
		if (confirm(t(key, { name: c.name }))) run(() => api(`/categories/${c.id}`, { method: 'DELETE' }));
	};

	// "More actions" menu of a category
	let menu = $state<{ id: number; anchor: HTMLElement } | null>(null);
	let menuCategory = $derived(menu ? findCategory(categories, menu.id)?.category : undefined);
	// Open move or merge dialog
	let dialog = $state<{ action: 'move' | 'merge'; id: number } | null>(null);
	let dialogSource = $derived(dialog ? findCategory(categories, dialog.id)?.category : undefined);

	const toggleMenu = (e: MouseEvent, c: Category) =>
		(menu = menu?.id === c.id ? null : { id: c.id, anchor: e.currentTarget as HTMLElement });

	let menuItems = $derived.by((): MenuItem[] => {
		const c = menuCategory;
		if (!c) return [];
		const move: MenuItem = {
			label: t('categories.moveMenu'),
			disabled: !moveOptions(categories, c).length,
			onselect: () => (dialog = { action: 'move', id: c.id })
		};
		return [
			{ label: t('categories.rename'), onselect: () => rename(c) },
			...(c.parent_id === null ? [] : [move]),
			{
				label: t('categories.mergeMenu'),
				disabled: !mergeOptions(categories, c).length,
				onselect: () => (dialog = { action: 'merge', id: c.id })
			},
			{ label: t('common.delete'), danger: true, onselect: () => remove(c) }
		];
	});

	async function dialogDone(id: number) {
		await run(async () => {});
		dialog = null;
		// The row that opened the dialog is gone: continue at the resulting category
		await tick();
		document.querySelector<HTMLElement>(`[data-menu="${id}"]`)?.focus();
	}
</script>

<svelte:head><title>{t('nav.categories')} · Budgie</title></svelte:head>

<p class="muted small intro">{t('categories.intro')}</p>
{#if error}<div class="error">{error}</div>{/if}
{#if notice}<div class="warn" role="status">{notice}</div>{/if}

{#snippet menuButton(c: Category, text?: string)}
	<button
		type="button"
		class={text ? 'ghost small' : 'ghost icon sm'}
		data-menu={c.id}
		title={t('categories.actions', { name: c.name })}
		aria-label={t('categories.actions', { name: c.name })}
		aria-haspopup="menu"
		aria-expanded={menu?.id === c.id}
		onclick={(e) => toggleMenu(e, c)}
	>
		<Ellipsis size={18} />
		{text}
	</button>
{/snippet}

<div class="grid">
	{#each categories as main, i (main.id)}
		<section class="card" style:--c={colorFor(i)}>
			<div class="head">
				<h2>
					<span class="dot" style:background="var(--c)"></span>
					<span class="clamp-2" title={main.name}>{main.name}</span>
				</h2>
				<Select
					options={kindOptions}
					value={main.kind}
					onchange={(k) => setKind(main, k)}
					size="sm"
					label={t('categories.kindLabel')}
					title={t('categories.kindLabel')}
				/>
			</div>
			<ul>
				{#each main.children as sub (sub.id)}
					<li>
						<span class="truncate" title={sub.name}>{sub.name}</span>
						{@render menuButton(sub)}
					</li>
				{/each}
			</ul>
			<form
				class="add"
				onsubmit={(e) => {
					e.preventDefault();
					addSub(main);
				}}
			>
				<input placeholder={t('categories.newSub')} bind:value={newSub[main.id]} required />
				<button class="secondary icon" aria-label={t('common.add')}><Plus size={18} /></button>
			</form>
			<!-- Not in the head: the name would not fit next to the kind select on narrow cards -->
			<div class="foot">{@render menuButton(main, t('categories.mainCategory'))}</div>
		</section>
	{/each}
	<section class="card new">
		<h2><Plus size={18} /> {t('categories.newMain')}</h2>
		<form
			class="add col"
			onsubmit={(e) => {
				e.preventDefault();
				addMain();
			}}
		>
			<input placeholder={t('common.name')} bind:value={newMain} required />
			<RadioGroup options={kindOptions} bind:value={newMainKind} label={t('categories.kindLabel')} class="kind" />
			<button>{t('common.create')}</button>
		</form>
	</section>
</div>

<ActionMenu anchor={menu?.anchor ?? null} items={menuItems} label={menuCategory?.name ?? ''} onclose={() => (menu = null)} />

{#if dialog && dialogSource}
	<CategoryDialog
		action={dialog.action}
		source={dialogSource}
		{categories}
		{budgeted}
		onclose={() => (dialog = null)}
		ondone={dialogDone}
	/>
{/if}

<style>
	.intro {
		margin: 0 0 1rem;
	}
	.grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(min(290px, 100%), 1fr));
		gap: 1rem;
	}
	.grid .card {
		margin: 0;
		min-width: 0;
		border-top: 4px solid var(--c, var(--border));
	}
	.grid .card.new {
		border: 2px dashed var(--border);
		box-shadow: none;
		background: transparent;
	}
	h2 {
		display: flex;
		align-items: center;
		gap: 0.55rem;
	}
	.sm {
		flex: none;
		width: 1.9rem;
		height: 1.9rem;
	}
	.head {
		display: flex;
		justify-content: space-between;
		align-items: center;
		gap: 0.5rem;
		margin-bottom: 0.75rem;
	}
	.head h2 {
		flex: 1;
		min-width: 0;
		margin: 0;
		overflow-wrap: break-word;
	}
	.head h2 .clamp-2 {
		min-width: 0;
	}
	.head :global(.select-trigger) {
		font-size: 0.8rem;
		padding: 0.3rem 0.45rem 0.3rem 0.65rem;
		flex: none;
	}
	.foot {
		display: flex;
		margin-top: 0.6rem;
	}
	.foot button {
		font-size: 0.8rem;
	}
	ul {
		list-style: none;
		padding: 0;
		margin: 0 0 0.75rem;
	}
	li {
		display: flex;
		justify-content: space-between;
		align-items: center;
		gap: 0.5rem;
		padding: 0.2rem 0.2rem 0.2rem 0.6rem;
		border-radius: 10px;
		min-height: 2.3rem;
		font-size: 0.93rem;
	}
	li:hover {
		background: var(--surface-2);
	}
	.add {
		display: flex;
		gap: 0.4rem;
	}
	.add input {
		flex: 1;
		min-width: 0;
	}
	.add.col {
		flex-direction: column;
	}
	.add :global(.kind) {
		display: grid;
	}
	/* the add card is narrow: keep the three kind labels untruncated */
	.add :global(.kind .opt) {
		padding-inline: 0.2rem;
	}
</style>
