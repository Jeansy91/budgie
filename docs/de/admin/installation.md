# Installation

Du brauchst etwa zehn Minuten, einen Linux-Server mit Docker und einen Reverse Proxy.

## Voraussetzungen

- Ein Linux-Server mit **Docker** und dem Compose-Plugin. Die Images gibt es für `linux/amd64`.
- Etwa **1 GB freier Arbeitsspeicher**, während Belege gelesen werden. Ohne Texterkennung reicht deutlich weniger, siehe [Konfiguration](configuration.md#belege).
- Ein **Reverse Proxy**. Die Compose-Datei ist für [Traefik](https://traefik.io) vorbereitet. Andere gehen auch, siehe [Reverse Proxy und HTTPS](reverse-proxy.md).
- Ein **Hostname** für Budgie, zum Beispiel `budgie.example.lan`, der auf deinen Proxy zeigt.

## Dateien holen

```sh
git clone https://github.com/Jeansy91/budgie.git
cd budgie
cp .env.example .env
```

Nötig sind nur `docker-compose.yml` und `.env.example`. Du kannst also auch nur diese beiden herunterladen.

## .env ausfüllen

Diese Werte zählen für den ersten Start:

| Variable | Was du einträgst |
|---|---|
| `POSTGRES_PASSWORD` | Ein langes zufälliges Passwort, nur Buchstaben und Ziffern: `openssl rand -hex 24` |
| `BUDGIE_HOST` | Den Hostnamen, ohne `https://` |
| `TRAEFIK_NETWORK` | Das Docker-Netzwerk, in dem dein Traefik hängt |
| `TRAEFIK_ENTRYPOINT`, `TRAEFIK_TLS` | Wie in deiner Traefik-Konfiguration. Voreingestellt sind `websecure` und `true`. |
| `BUDGIE_COOKIE_SECURE` | `false` nur, wenn du Budgie ohne HTTPS nutzt. Sonst kann sich niemand anmelden. |

Der Rest hat Zeit. Alle Variablen stehen unter [Konfiguration](configuration.md).

> [!NOTE]
> Leg das Datenbankpasswort vor dem ersten Start fest. PostgreSQL liest es nur, wenn es die Datenbank anlegt. Änderst du es später in der `.env`, ändert es sich nicht in der Datenbank.

## Starten

```sh
docker compose pull
docker compose up -d
```

Beim ersten Start richtet die API die Datenbank ein. Öffne danach `https://<dein Hostname>`. Weiter geht es mit den [ersten Schritten](first-steps.md).

![Die Einrichtungsseite beim ersten Besuch](../../screenshots/setup-light-de.webp)

> [!IMPORTANT]
> Richte Budgie gleich nach dem Start ein. Bis dahin kann jeder, der die Seite erreicht, das erste Konto anlegen.

## Was läuft

| Dienst | Aufgabe | Netzwerk |
|---|---|---|
| `web` | Weboberfläche, Port 3000 | Reverse Proxy |
| `api` | API unter `/api`, Port 8000 | Reverse Proxy und intern |
| `db` | PostgreSQL 16, Daten im Volume `db-data` | nur intern |
| `ollama` | Sprachmodell, nur mit dem Profil `ai` | intern, nach außen nur für Modell-Downloads |

Auf dem Server selbst werden keine Ports geöffnet. Alles läuft über den Reverse Proxy.

## Images selbst bauen

```sh
docker compose up -d --build
```

Auch dann brauchst du eine eigene FinTS-Produkt-ID. Die Images enthalten keine.
