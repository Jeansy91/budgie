# Konfiguration

Alle Einstellungen sind Umgebungsvariablen in der Datei `.env` neben der `docker-compose.yml`. Nach einer Änderung:

```sh
docker compose up -d
```

## Grundlagen

| Variable | Voreinstellung | Bedeutung |
|---|---|---|
| `BUDGIE_VERSION` | `latest` | Welche Images geladen werden, siehe [Sicherung und Updates](backup-and-updates.md#versionen) |
| `POSTGRES_PASSWORD` | Pflicht | Passwort der Datenbank |
| `BUDGIE_HOST` | Pflicht | Hostname von Budgie, ohne `https://` |
| `BUDGIE_ORIGIN` | `https://` und der Hostname | Vollständige Adresse der Weboberfläche. Nur nötig ohne HTTPS oder mit ungewöhnlichem Port. Passkeys sind daran gebunden. |
| `BUDGIE_COOKIE_SECURE` | `true` | Sitzungs-Cookie nur über HTTPS senden |
| `TRAEFIK_NETWORK` | `traefik` | Docker-Netzwerk des Reverse Proxys |
| `TRAEFIK_ENTRYPOINT` | `websecure` | Entrypoint in Traefik |
| `TRAEFIK_TLS` | `true` | TLS auf den Traefik-Routern |

## Bankabruf

Woher du diese Werte bekommst, steht unter [Bankzugriff einrichten](bank-access.md).

| Variable | Voreinstellung | Bedeutung |
|---|---|---|
| `BUDGIE_FINTS_PRODUCT_ID` | leer | Deine FinTS-Produkt-ID. Pflicht für den Bankabruf. |
| `BUDGIE_SECRET_KEY` | leer | Schlüssel für gespeicherte Bankzugänge und die Geheimnisse der Authenticator-Apps. Pflicht für den Bankabruf und die Zwei-Faktor-Anmeldung. |
| `BUDGIE_FINTS_AUTO_SYNC` | `true` | Automatischen Abruf erlauben. `false` schaltet ihn für die ganze Installation aus. |

## Kategorien und KI

| Variable | Voreinstellung | Bedeutung |
|---|---|---|
| `BUDGIE_AI_ENABLED` | `true` | Die eingebaute KI, die aus deinen Korrekturen lernt |
| `BUDGIE_AI_AUTO_THRESHOLD` | `0.6` | Ab dieser Sicherheit (0 bis 1) ordnet die KI selbst zu. Darunter macht sie nur einen Vorschlag. |
| `BUDGIE_OLLAMA_URL` | leer | Adresse von Ollama, zum Beispiel `http://ollama:11434`. Leer heißt: kein Sprachmodell. |
| `BUDGIE_OLLAMA_MODEL` | `qwen2.5:7b` | Modell für unklare Buchungen |
| `OLLAMA_VERSION` | `latest` | Version des Ollama-Images |
| `OLLAMA_MEMORY_LIMIT` | `16g` | Speichergrenze des Ollama-Containers |

Eine höhere Schwelle bedeutet weniger Fehler, aber mehr, was du selbst bestätigen musst. Eine niedrigere bedeutet das Gegenteil.

## Belege

| Variable | Voreinstellung | Bedeutung |
|---|---|---|
| `BUDGIE_OCR_ENABLED` | `true` | Fotos und gescannte PDFs lesen. Der Container `api` braucht dann zeitweise etwa 1 GB Arbeitsspeicher. |

Mit `false` werden Fotos nur angehängt. PDFs, die echten Text enthalten, liest Budgie weiterhin.

## Die offizielle Bankenliste nutzen

Mit der FinTS-Registrierung bekommst du die offizielle Liste der Bankadressen (`fints_institute.csv`). Sie ist neuer als das Verzeichnis, das Budgie mitbringt. Leg die Datei neben die Compose-Datei und ergänze in der `docker-compose.override.yml`:

```yaml
services:
  api:
    environment:
      BUDGIE_FINTS_INSTITUTES_FILE: /data/fints_institute.csv
    volumes:
      - ./fints_institute.csv:/data/fints_institute.csv:ro
```
