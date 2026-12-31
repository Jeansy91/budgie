# Lokales Sprachmodell

Budgie sortiert mit einer kleinen eingebauten KI, die aus deinen Korrekturen lernt. Ist sie unsicher, kann ein Sprachmodell noch einmal draufschauen. Es läuft mit [Ollama](https://ollama.com) auf deiner eigenen Hardware. Eine CPU reicht, mit einer Grafikkarte geht es schneller.

Du kommst auch ohne aus. Nach ein paar Wochen Korrekturen kennt die eingebaute KI die meisten deiner Empfänger.

## Was es braucht

- Etwa **6 bis 8 GB Arbeitsspeicher** für ein Modell mit 7 bis 8 Milliarden Parametern.
- **Zeit:** einige Sekunden pro Buchung auf einer CPU, weniger mit einer Grafikkarte. Es arbeitet nach einem Import im Hintergrund.
- Einige Gigabyte Speicherplatz für das Modell.

## Einschalten

1. Ollama starten:

   ```sh
   docker compose --profile ai up -d
   ```

2. Ein Modell laden:

   ```sh
   docker compose exec ollama ollama pull qwen2.5:7b
   ```

3. Die Adresse in die `.env` eintragen:

   ```sh
   BUDGIE_OLLAMA_URL=http://ollama:11434
   ```

4. Die API neu starten:

   ```sh
   docker compose up -d api
   ```

Unter **Kategorien › Automatik** steht das Sprachmodell jetzt auf **Bereit**.

Für spätere Updates ergänzt du `COMPOSE_PROFILES=ai` in der `.env`. Dann nimmt `docker compose up -d` Ollama von selbst mit.

## Eine Grafikkarte nutzen

Mit der Compose-Datei läuft Ollama auf der CPU. Für eine NVIDIA-Karte:

1. Installiere das [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) auf dem Server.
2. Leg neben `docker-compose.yml` eine Datei `docker-compose.override.yml` mit diesem Inhalt an:

   ```yaml
   services:
     ollama:
       deploy:
         resources:
           reservations:
             devices:
               - driver: nvidia
                 count: all
                 capabilities: [gpu]
   ```

3. Führe `docker compose --profile ai up -d` noch einmal aus.

Andere Karten und Geräte gehen, wenn Ollama sie unterstützt, siehe die [Docker-Anleitung von Ollama](https://docs.ollama.com/docker).

## Ein anderes Modell

Lade es wie in Schritt 2 und trag den Namen als `BUDGIE_OLLAMA_MODEL` ein. Kleinere Modelle sind schneller und machen mehr Fehler.

Ein Ollama, das schon woanders läuft, geht auch, wenn der Container `api` es erreicht. Die Buchungstexte wandern dann zu diesem Rechner.

## Was es zu sehen bekommt

Für jede unklare Buchung: Empfänger, Text und Betrag, die Liste deiner Kategorien und ein paar ähnliche Buchungen, die du schon zugeordnet hast. Alles bleibt zwischen den beiden Containern. Ins Internet kommt Ollama nur, um Modelle zu laden.

## Ausschalten

Leere `BUDGIE_OLLAMA_URL`, dann:

```sh
docker compose up -d api
docker compose --profile ai stop ollama
```
