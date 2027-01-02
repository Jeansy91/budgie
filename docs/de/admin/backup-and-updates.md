# Sicherung und Updates

Alles, was Budgie weiß, steht in der PostgreSQL-Datenbank: Buchungen, Kategorien, Regeln, Notizen, Belege und Logos. Deine Einstellungen stehen in der `.env`.

## Sichern

```sh
docker compose exec -T db pg_dump -U budgie -Fc budgie > budgie-$(date +%F).dump
```

Das geht, während Budgie läuft. Bewahre außerdem eine Kopie auf von:

- `.env`, vor allem `BUDGIE_SECRET_KEY`. Leg sie getrennt von der Datenbanksicherung ab: Zusammen öffnen sie die gespeicherten Bankzugänge.
- `docker-compose.override.yml`, falls du eine hast.

Eine tägliche Sicherung um 3 Uhr mit cron, 30 Tage aufbewahrt (Pfade anpassen):

```
0 3 * * * cd /opt/budgie && docker compose exec -T db pg_dump -U budgie -Fc budgie > /backup/budgie-$(date +\%F).dump && find /backup -name 'budgie-*.dump' -mtime +30 -delete
```

Die Datei enthält deine Buchungen in lesbarer Form. Bewahre sie dort auf, wo nur du herankommst.

## Wiederherstellen

> [!WARNING]
> Das ersetzt alles, was in der jetzigen Datenbank steht.

```sh
docker compose stop api web
docker compose exec -T db dropdb -U budgie --if-exists budgie
docker compose exec -T db createdb -U budgie budgie
docker compose exec -T db pg_restore -U budgie -d budgie < budgie-2026-12-31.dump
docker compose up -d
```

Auf einem neuen Server kopierst du zuerst `.env` und die Compose-Dateien, startest nur die Datenbank mit `docker compose up -d db` und führst dann dieselben Befehle aus.

Probier das Wiederherstellen einmal aus, bevor du es brauchst.

## Aktualisieren

1. Lies den [Changelog](https://github.com/Jeansy91/budgie/blob/main/CHANGELOG.md) (Englisch). Unter Version 1.0 kann eine neue Minor-Version Änderungen enthalten, bei denen du etwas anpassen musst.
2. Mach eine Sicherung.
3. Aktualisiere:

   ```sh
   docker compose pull
   docker compose up -d
   ```

Die API passt die Datenbank beim Start an. Hast du das Repository geklont, holt `git pull` Änderungen an der Compose-Datei.

## Versionen

`BUDGIE_VERSION` in der `.env` bestimmt, was geladen wird:

| Wert | Inhalt |
|---|---|
| `latest` | Das neueste [Release](https://github.com/Jeansy91/budgie/releases). Das ist die Voreinstellung. |
| `0.6` | Das neueste Patch-Release von 0.6 |
| `0.6.0` | Genau dieses Release |
| `edge` | Der aktuelle Entwicklungsstand |
| `sha-89f1785` | Ein bestimmter Commit |

> [!WARNING]
> Zurück auf eine ältere Version geht es nicht, denn Änderungen an der Datenbank laufen nur vorwärts. Das gilt auch von `edge` zurück auf ein älteres Release. Der Weg zurück ist eine Sicherung von vor dem Update.
