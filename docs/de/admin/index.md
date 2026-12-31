# Admin-Handbuch

Dieses Handbuch ist für alle, die einen Budgie-Server betreiben. Es beschreibt, wie du ihn installierst, mit deiner Bank verbindest und in Schuss hältst. Wie man die App benutzt, steht im [Benutzerhandbuch](../user/index.md).

Budgie besteht aus wenigen Docker-Containern: Weboberfläche, API und PostgreSQL-Datenbank, dazu auf Wunsch ein Sprachmodell. Es ist für einen Haushalt mit einer Handvoll Personen gedacht und für dein Heimnetz, nicht für das Internet.

## Einrichten

1. [Installation](installation.md): Docker Compose, die Datei `.env` und der erste Start.
2. [Reverse Proxy und HTTPS](reverse-proxy.md): Traefik oder ein anderer Proxy.
3. [Erste Schritte](first-steps.md): Haushalt anlegen und die ersten Buchungen holen.
4. [Bankzugriff einrichten](bank-access.md): FinTS-Produkt-ID und Schlüssel.
5. [Haushalt und Nutzer](users.md): Zugänge für alle, gemeinsame und private Konten.

## Betreiben

- [Konfiguration](configuration.md): alle Umgebungsvariablen.
- [Lokales Sprachmodell](language-model.md): Hilfe bei unklaren Buchungen, wenn du möchtest.
- [Sicherung und Updates](backup-and-updates.md)
- [Datenschutz und Sicherheit](privacy.md): was gespeichert wird und was den Server verlässt.
- [Fehlerbehebung](troubleshooting.md)

## Was du vorher entscheiden solltest

| Frage | Einfache Antwort |
|---|---|
| Von der Bank abrufen oder Dateien hochladen? | CSV-Dateien gehen sofort. Für den Bankabruf brauchst du eine kostenlose Produkt-ID, und die dauert etwas. Fang mit CSV an und ergänze den Abruf später: Budgie erkennt, was schon da ist. |
| Nur zu Hause oder auch unterwegs? | Nimm für den Zugriff von außen ein VPN wie WireGuard. Stell Budgie nicht offen ins Internet, siehe [Datenschutz und Sicherheit](privacy.md#nicht-offen-ins-internet). |
| Mit Sprachmodell? | Lass es am Anfang weg. Die eingebaute KI lernt aus deinen Korrekturen und braucht kaum Ressourcen. |

**Konten**, **Kategorien** und **Einstellungen** sind in diesem Handbuch Seiten der Web-App. Du findest sie links im Menü, auf dem Handy unten.
