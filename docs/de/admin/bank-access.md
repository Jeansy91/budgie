# Bankzugriff einrichten

Budgie spricht über FinTS mit deiner Bank. Das ist die Schnittstelle, die deutsche Banken für Finanzprogramme anbieten. Du setzt einmal zwei Werte, danach kann jede Person im Haushalt ihren Bankzugang hinzufügen.

Ohne diese Werte gibt es nur den [CSV-Import](../user/csv-import.md).

## 1. Produkt-ID registrieren

Jedes FinTS-Programm braucht eine Produkt-ID der Deutschen Kreditwirtschaft. Die Registrierung ist kostenlos und auch für Privatpersonen offen:

[hbci-zka.de/register](https://www.hbci-zka.de/register/prod_register.htm)

Die ID kommt per E-Mail. Trag sie in die `.env` ein:

```sh
BUDGIE_FINTS_PRODUCT_ID=deine-produkt-id
```

Die ID ist für dich bestimmt. Veröffentliche sie nicht und leg sie nicht in ein öffentliches Repository.

## 2. Schlüssel erzeugen

Budgie speichert Bankzugänge verschlüsselt. Den Schlüssel dafür erzeugst du so:

```sh
openssl rand -base64 32
```

```sh
BUDGIE_SECRET_KEY=die-ausgabe-des-befehls
```

> [!IMPORTANT]
> Bewahre diesen Schlüssel sicher auf, getrennt von der Datenbanksicherung. Ohne ihn lassen sich gespeicherte Bankzugänge nicht entschlüsseln, und alle müssen ihren neu anlegen. Die Buchungen betrifft das nicht.

## 3. Neu starten

```sh
docker compose up -d
```

**Konten › Hinzufügen › Bankzugang** ist jetzt verfügbar. Wie es weitergeht, steht unter [Bankabruf](../user/bank-sync.md).

## Welche Banken gehen

Das Verzeichnis enthält rund 2.000 Bankleitzahlen mit FinTS-Adresse, darunter Sparkassen, Volksbanken und Raiffeisenbanken, ING, DKB, comdirect, Commerzbank, Deutsche Bank, Postbank, Consorsbank, HypoVereinsbank und Targobank.

- Budgie wurde zuerst für die **ING** gebaut. Die automatischen Tests nutzen eine simulierte Bank, deine kann sich also anders verhalten. [Rückmeldungen](https://github.com/Jeansy91/budgie/issues/new/choose) helfen.
- **N26, Revolut** und andere Banken ohne FinTS gehen nur per CSV.
- **chipTAN mit Flickergrafik** erscheint als Startcode zum Eintippen. Bilder für chipTAN QR und photoTAN werden angezeigt.

Adressen ändern sich ab und zu. Ist eine Bank nicht erreichbar, such in ihrer Hilfe nach „FinTS“ oder „HBCI PIN/TAN“ und trag die Adresse beim Anlegen des Zugangs unter **Erweitert** ein. Du kannst auch die [offizielle Bankenliste](configuration.md#die-offizielle-bankenliste-nutzen) verwenden.

## Automatischer Abruf

Jede Person entscheidet für ihren Zugang, ob Budgie im Hintergrund abruft. Dafür wird die PIN gespeichert, verschlüsselt mit deinem Schlüssel. Willst du das auf deinem Server gar nicht, setz `BUDGIE_FINTS_AUTO_SYNC=false`.
