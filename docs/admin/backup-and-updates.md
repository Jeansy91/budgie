# Backup and updates

Everything Budgie knows is in the PostgreSQL database: transactions, categories, rules, notes, receipts and logos. Your settings are in `.env`.

## Back up

```sh
docker compose exec -T db pg_dump -U budgie -Fc budgie > budgie-$(date +%F).dump
```

This works while Budgie is running. Also keep a copy of:

- `.env`, above all `BUDGIE_SECRET_KEY`. Store it apart from the database backup: together they open the stored bank logins.
- `docker-compose.override.yml`, if you have one.

A daily backup at 3 am with cron, kept for 30 days (adjust the paths):

```
0 3 * * * cd /opt/budgie && docker compose exec -T db pg_dump -U budgie -Fc budgie > /backup/budgie-$(date +\%F).dump && find /backup -name 'budgie-*.dump' -mtime +30 -delete
```

The file contains your bank transactions in readable form. Keep it where only you have access.

## Restore

> [!WARNING]
> This replaces everything in the current database.

```sh
docker compose stop api web
docker compose exec -T db dropdb -U budgie --if-exists budgie
docker compose exec -T db createdb -U budgie budgie
docker compose exec -T db pg_restore -U budgie -d budgie < budgie-2026-12-31.dump
docker compose up -d
```

On a new server, first copy `.env` and the Compose files, start only the database with `docker compose up -d db`, and then run the same commands.

Try the restore once before you need it.

## Update

1. Read the [changelog](https://github.com/Jeansy91/budgie/blob/main/CHANGELOG.md). Below version 1.0, a new minor version may contain breaking changes.
2. Make a backup.
3. Update:

   ```sh
   docker compose pull
   docker compose up -d
   ```

The API adapts the database when it starts. If you cloned the repository, `git pull` brings changes to the Compose file.

## Versions

`BUDGIE_VERSION` in `.env` decides what is pulled:

| Value | Contents |
|---|---|
| `latest` | The newest [release](https://github.com/Jeansy91/budgie/releases). This is the default. |
| `0.5` | The newest patch release of 0.5 |
| `0.5.0` | Exactly this release |
| `edge` | The current development state |
| `sha-89f1785` | A specific commit |

> [!WARNING]
> You cannot go back to an older version, because database changes only run forward. That includes the step from `edge` back to an older release. The way back is a backup from before the update.
