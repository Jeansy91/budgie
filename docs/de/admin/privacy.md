# Datenschutz und Sicherheit

Budgie ist so gebaut, dass deine Bankdaten auf deinem Server bleiben. Telemetrie gibt es nicht.

## Was deinen Server verlässt

| Wer wird kontaktiert | Wann | Was wird gesendet |
|---|---|---|
| Deine Bank | Beim Abruf oder nach dem Zeitplan, den du einstellst | Anmeldename, PIN, deine Produkt-ID und die Anfrage nach Umsätzen |
| Eine Website, die du nennst | Nur wenn du für einen Empfänger **Logo holen** wählst | Ein Aufruf der Seite und ihres Symbols, von deinem Server aus |
| Die Modellbibliothek von Ollama | Nur wenn du ein Modell lädst | Der Name des Modells |

Sortieren, Texterkennung und Sprachmodell funktionieren ohne Internet. Die Logos bekannter Firmen sind Teil von Budgie, also erfährt keine Firma, dass du dort einkaufst. Bei Amazon oder PayPal meldet sich Budgie nie an.

## Was gespeichert wird, und wie

| Daten | Speicherung |
|---|---|
| Buchungen, Notizen, Belege | In der Datenbank, unverschlüsselt. Schütz den Server und die Sicherungen. |
| Anmeldename und Kunden-ID der Bank | Verschlüsselt mit `BUDGIE_SECRET_KEY` |
| Banking-PIN | Nicht gespeichert. Nur beim automatischen Abruf, und dann mit demselben Schlüssel verschlüsselt |
| TANs | Nicht gespeichert |
| Passwörter der Nutzer | Als scrypt-Hash |
| Geheimnis der Authenticator-App | Verschlüsselt mit `BUDGIE_SECRET_KEY` |
| Wiederherstellungscodes | Als Hash |
| Passkeys | Nur der öffentliche Schlüssel. Der private bleibt auf dem Gerät. |
| Exporte von Amazon und PayPal | Nur, was eine Bestellung oder Zahlung ausmacht. Adressen, E-Mail-Adressen, Telefonnummern und Sendungsnummern werden übersprungen. |

Eine gespeicherte PIN wird gelöscht, wenn die Person den automatischen Abruf ausschaltet, wenn sich der Zugang ändert und wenn die Bank sie ablehnt. Wer Datenbank und Schlüssel hat, könnte sie lesen.

## Nicht offen ins Internet

Budgie ist für das Heimnetz gedacht. Es hat keinen Schutz gegen das Durchprobieren von Passwörtern. Mit der [Zwei-Faktor-Anmeldung](../user/settings.md#zwei-faktor-anmeldung) nützt ein erratenes Passwort nichts, sie ist aber aus, bis eine Person sie einschaltet. Nimm für den Zugriff von unterwegs ein VPN wie WireGuard.

## Empfehlungen

- Nutz auch zu Hause HTTPS und lass `BUDGIE_COOKIE_SECURE` auf `true`.
- Schalte die Zwei-Faktor-Anmeldung ein, zumindest für Admins.
- Nimm lange zufällige Werte für `POSTGRES_PASSWORD` und `BUDGIE_SECRET_KEY`.
- Bewahre den Schlüssel und die Datenbanksicherung an verschiedenen Orten auf.
- Bleib bei den Releases aktuell. Nur das neueste bekommt Sicherheitskorrekturen.

Eine Sitzung gilt 30 Tage. **Abmelden** beendet die Sitzungen dieser Person auf allen Geräten.

## Sicherheitslücke melden

Bitte melde sie vertraulich, wie in der [Sicherheitsrichtlinie](https://github.com/Jeansy91/budgie/security/policy) beschrieben, nicht als öffentliches Issue.
