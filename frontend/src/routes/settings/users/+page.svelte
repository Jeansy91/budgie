<script lang="ts">
	import { api } from '#lib/api.ts';
	import { Checkbox, PageHeader, PasswordInput } from '#lib/ui/index.ts';
	import { t } from '#lib/i18n/index.svelte.ts';
	import { initials } from '#lib/colors.ts';
	import type { User } from '#lib/types.ts';

	let { data } = $props();
	let users = $state<User[]>([]);
	let error = $state('');
	let notice = $state('');
	let newUser = $state({ username: '', display_name: '', password: '', is_admin: false });

	const load = () =>
		api<User[]>('/users')
			.then((u) => (users = u))
			.catch((e) => (error = e.message));
	load();

	async function run(fn: () => Promise<unknown>, ok: string) {
		try {
			await fn();
			error = '';
			notice = ok;
		} catch (e) {
			error = (e as Error).message;
			notice = '';
		}
		await load();
	}
	const addUser = (e: SubmitEvent) => {
		e.preventDefault();
		run(async () => {
			await api('/users', { method: 'POST', body: newUser });
			newUser = { username: '', display_name: '', password: '', is_admin: false };
		}, t('settings.userCreated'));
	};
	const deleteUser = (u: User) => {
		if (confirm(t('settings.confirmDeleteUser', { name: u.display_name })))
			run(() => api(`/users/${u.id}`, { method: 'DELETE' }), t('settings.userDeleted'));
	};
</script>

<svelte:head><title>{t('settings.users')} · Budgie</title></svelte:head>

<PageHeader title={t('settings.users')} backHref="/settings" backLabel={t('nav.settings')} subtitle={t('settings.myAccount.usersIntro')} />
{#if error}<div class="error">{error}</div>{/if}
{#if notice}<div class="ok">{notice}</div>{/if}

<section class="card narrow">
	<table class="users">
		<tbody>
			{#each users as u (u.id)}
				<tr>
					<td>
						<span class="user">
							<span class="av">{initials(u.display_name)}</span>
							<span class="who">
								<strong class="truncate" title={u.display_name}>{u.display_name}</strong>
								<span class="muted small truncate" title="@{u.username}">@{u.username}</span>
							</span>
							{#if u.is_admin}<span class="badge accent">Admin</span>{/if}
						</span>
					</td>
					<td class="amount">
						{#if data.me?.is_admin && u.id !== data.me.id}<button class="link small" onclick={() => deleteUser(u)}>
								{t('settings.deleteUser')}
							</button>{/if}
					</td>
				</tr>
			{/each}
		</tbody>
	</table>
	{#if data.me?.is_admin}
		<form class="row" style="margin-top: 1rem" onsubmit={addUser}>
			<label>{t('common.name')} <input bind:value={newUser.display_name} required /></label>
			<label>{t('auth.username')} <input bind:value={newUser.username} required pattern="[A-Za-z0-9._\-]+" /></label>
			<label>
				{t('auth.password')}
				<PasswordInput bind:value={newUser.password} minlength={8} required autocomplete="new-password" />
			</label>
			<Checkbox bind:checked={newUser.is_admin} class="admin">Admin</Checkbox>
			<button>{t('settings.createUser')}</button>
		</form>
	{/if}
</section>

<style>
	.narrow {
		max-width: 56rem;
	}
	/* Let the name cell take the remaining width and shrink instead of widening the table */
	.users td:first-child {
		width: 100%;
		max-width: 0;
	}
	.users td:last-child {
		width: 1%;
	}
	.user {
		display: flex;
		align-items: center;
		gap: 0.7rem;
		min-width: 0;
	}
	.user .who {
		display: flex;
		flex-direction: column;
		min-width: 0;
	}
	.user .badge {
		flex: none;
	}
	.av {
		flex: none;
		display: grid;
		place-items: center;
		width: 2.2rem;
		height: 2.2rem;
		border-radius: 999px;
		background: var(--gradient);
		color: #fff;
		font-weight: 700;
		font-size: 0.78rem;
	}
	form :global(.admin) {
		height: 2.6rem;
	}
</style>
