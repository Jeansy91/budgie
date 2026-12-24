<!--
	"Receipts" section of the transaction details: attach files (picker, camera or drag and drop),
	open and remove them, start the text recognition and review the items found on them.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { deleteReceipt, listReceipts, readReceipt, receiptFileUrl, uploadReceipt } from '#lib/api.ts';
	import SplitEditor from '#lib/transactions/SplitEditor.svelte';
	import { MiddleTruncate } from '#lib/ui/index.ts';
	import { fileSize } from '#lib/format.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import type { Category, Receipt, Transaction } from '#lib/types.ts';
	import FileText from '@lucide/svelte/icons/file-text';
	import ImageIcon from '@lucide/svelte/icons/image';
	import ListChecks from '@lucide/svelte/icons/list-checks';
	import Paperclip from '@lucide/svelte/icons/paperclip';
	import ScanText from '@lucide/svelte/icons/scan-text';
	import Trash from '@lucide/svelte/icons/trash-2';

	let {
		tx,
		categories,
		oncount,
		onsaved
	}: {
		tx: Transaction;
		categories: Category[];
		/** The number of receipts changed */
		oncount: (count: number) => void;
		/** Reviewed items were applied to the transaction */
		onsaved: (tx: Transaction) => void;
	} = $props();

	let receipts = $state<Receipt[]>([]);
	let error = $state('');
	let uploading = $state(false);
	let dragging = $state(false);
	let removing = $state<number | null>(null);
	/** The receipt whose text is being recognized */
	let reading = $state<number | null>(null);
	let reviewing = $state<Receipt | null>(null);
	let input = $state<HTMLInputElement>();

	onMount(async () => {
		try {
			receipts = await listReceipts(tx.id);
		} catch (e) {
			error = (e as Error).message;
		}
	});

	const hasItems = (r: Receipt) => r.status === 'parsed' && r.items.length > 0;

	async function read(receipt: Receipt) {
		if (reading !== null) return;
		reading = receipt.id;
		error = '';
		try {
			const updated = await readReceipt(receipt.id);
			receipts = receipts.map((r) => (r.id === updated.id ? updated : r));
			if (hasItems(updated)) reviewing = updated;
		} catch (e) {
			error = (e as Error).message;
		} finally {
			reading = null;
		}
	}

	async function upload(files: FileList | null | undefined) {
		if (!files?.length || uploading) return;
		const list = [...files];
		const id = tx.id;
		uploading = true;
		error = '';
		let found: Receipt | null = null;
		try {
			for (const file of list) {
				const receipt = await uploadReceipt(id, file);
				receipts = [...receipts, receipt];
				oncount(receipts.length);
				if (hasItems(receipt)) found ??= receipt;
			}
		} catch (e) {
			error = (e as Error).message;
		} finally {
			uploading = false;
			if (input) input.value = '';
		}
		reviewing = found;
	}

	async function remove(receipt: Receipt) {
		removing = null;
		try {
			await deleteReceipt(receipt.id);
			receipts = receipts.filter((r) => r.id !== receipt.id);
			oncount(receipts.length);
			error = '';
		} catch (e) {
			error = (e as Error).message;
		}
	}

	const hasFiles = (e: DragEvent) => e.dataTransfer?.types.includes('Files') ?? false;

	function dragover(e: DragEvent) {
		if (!hasFiles(e)) return;
		e.preventDefault();
		dragging = true;
	}

	function dragleave(e: DragEvent) {
		if (!(e.currentTarget as Element).contains(e.relatedTarget as Node | null)) dragging = false;
	}

	function drop(e: DragEvent) {
		if (!hasFiles(e)) return;
		e.preventDefault();
		dragging = false;
		upload(e.dataTransfer?.files);
	}

	function reviewed(updated: Transaction, receipt: Receipt | null) {
		if (receipt) receipts = receipts.map((r) => (r.id === receipt.id ? receipt : r));
		onsaved(updated);
	}
</script>

<section role="group" aria-label={t('receipts.title')} class:dragging ondragover={dragover} ondragleave={dragleave} ondrop={drop}>
	<h3>{t('receipts.title')}</h3>
	{#if error}<div class="error">{error}</div>{/if}
	{#if receipts.length}
		<ul>
			{#each receipts as r (r.id)}
				<li>
					<div class="file">
						{#if r.content_type.startsWith('image/')}<ImageIcon size={18} />{:else}<FileText size={18} />{/if}
						<a href={receiptFileUrl(r.id)} target="_blank" rel="external noopener" aria-label={t('receipts.open', { name: r.filename })}>
							<MiddleTruncate text={r.filename} />
						</a>
						<span class="size">{fileSize(r.size)}</span>
						<button
							type="button"
							class="ghost icon"
							onclick={() => (removing = r.id)}
							aria-label={t('receipts.remove', { name: r.filename })}
							title={t('receipts.remove', { name: r.filename })}
						>
							<Trash size={16} />
						</button>
					</div>
					{#if removing === r.id}
						<div class="confirm-remove">
							<span>{t('receipts.confirmRemove')}</span>
							<button type="button" class="ghost" onclick={() => (removing = null)}>{t('common.cancel')}</button>
							<button type="button" class="danger" onclick={() => remove(r)}>{t('receipts.confirmYes')}</button>
						</div>
					{/if}
					{#if r.status === 'parsed'}
						<button type="button" class="secondary review" onclick={() => (reviewing = r)}>
							<ListChecks size={14} />
							{r.applied ? t('receipts.view') : t('receipts.review')}
						</button>
					{:else if r.can_read}
						<button type="button" class="secondary review" disabled={reading !== null} aria-busy={reading === r.id} onclick={() => read(r)}>
							<ScanText size={14} />
							{reading === r.id ? t('receipts.uploading') : t('receipts.read')}
						</button>
					{:else}
						<p class="hint">
							{r.read_by === 'ocr' ? t('receipts.nothingRead') : r.status === 'image' ? t('receipts.image') : t('receipts.noText')}
						</p>
					{/if}
				</li>
			{/each}
		</ul>
	{/if}
	<input
		bind:this={input}
		type="file"
		accept="application/pdf,image/jpeg,image/png,image/webp"
		hidden
		onchange={(e) => upload(e.currentTarget.files)}
	/>
	<button type="button" class="secondary add" disabled={uploading} aria-busy={uploading} onclick={() => input?.click()}>
		<Paperclip size={16} />
		{uploading ? t('receipts.uploading') : t('receipts.add')}
	</button>
	<p class="hint">{t('receipts.dropHint')}</p>
</section>

{#if reviewing}
	<SplitEditor {tx} {categories} receipt={reviewing} onclose={() => (reviewing = null)} onsaved={reviewed} />
{/if}

<style>
	/* Matches the other sections of the detail panel */
	section {
		padding: 1rem 0;
		border-top: 1px solid var(--border);
		/* The panel's "section + section" rule does not reach across components */
		border-bottom: 1px solid var(--border);
	}
	section.dragging {
		outline: 2px dashed var(--accent);
		outline-offset: 2px;
		border-radius: var(--radius-sm);
		background: color-mix(in srgb, var(--accent-soft) 40%, transparent);
	}
	h3 {
		margin: 0 0 0.65rem;
		font-size: 0.72rem;
		font-weight: 650;
		text-transform: uppercase;
		letter-spacing: 0.06em;
		color: var(--faint);
	}
	ul {
		list-style: none;
		margin: 0 0 0.6rem;
		padding: 0;
	}
	li {
		padding: 0.3rem 0;
	}
	li + li {
		border-top: 1px solid var(--border);
	}
	.file {
		display: flex;
		align-items: center;
		gap: 0.6rem;
		font-size: 0.9rem;
	}
	.file > :global(svg) {
		flex: none;
		color: var(--muted);
	}
	a {
		flex: 1;
		min-width: 0;
	}
	.size {
		flex: none;
		font-size: 0.8rem;
		color: var(--muted);
		white-space: nowrap;
	}
	.file button {
		flex: none;
	}
	.confirm-remove {
		display: flex;
		flex-wrap: wrap;
		justify-content: flex-end;
		align-items: center;
		gap: 0.4rem;
		font-size: 0.85rem;
	}
	.confirm-remove span {
		flex: 1 1 100%;
	}
	.review {
		padding: 0.35rem 0.75rem;
		font-size: 0.82rem;
	}
	.add {
		width: 100%;
	}
	.hint {
		margin: 0.4rem 0 0;
		font-size: 0.8rem;
		color: var(--muted);
	}
</style>
