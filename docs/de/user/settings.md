# Einstellungen

Unter **Einstellungen** steht, was für den ganzen Haushalt gilt, und ein paar Dinge nur für dich.

![Die Einstellungen](../../screenshots/settings-light-de.webp)

## Gehalt und Budgetmonat

Viele bekommen ihr Gehalt am Monatsende und leben im nächsten Monat davon. Mit **Gehalt dem Folgemonat zuordnen** zählt so eine Zahlung für den nächsten Monat. Der Buchungstag bleibt, wie er ist.

- **Zeitraum zum Monatsende:** wie viele Tage vor dem Monatsende zählen, zwischen 1 und 15. Voreingestellt sind 7.
- **Kategorien und Auftraggeber:** was als Gehalt gilt. Von Haus aus ist das die Kategorie *Gehalt*. Auftraggeber kannst du mit Namen ergänzen.

Für eine einzelne Buchung wählst du den Monat in ihren Details unter **Zählt im Monat**. Das geht auch bei Ausgaben.

## Umbuchungen zwischen eigenen Konten

Wandert Geld zwischen deinen eigenen Konten, ist das weder Einnahme noch Ausgabe. **Umbuchungen automatisch erkennen** merkt das an der IBAN der Gegenseite.

Unter **Eigene Konten** ergänzt du Konten, die nicht in Budgie sind, etwa ein Sparkonto bei einer anderen Bank.

Wird eine Umbuchung nicht erkannt, fehlt meist die IBAN, wie in vielen CSV-Dateien. Dann:

- öffne die Buchung und wähl **Als Umbuchung markieren**, oder
- leg eine [Regel](categorization.md#regeln) mit einer Kategorie der Art *Umbuchung* an.

## Personen

**Wer Budgie nutzt** listet alle im Haushalt auf. Admins können hier [Personen hinzufügen und löschen](../admin/users.md).

## Nur für dich

- **Sprache:** Deutsch, Englisch oder automatisch nach deinem Browser.
- **Passwort ändern:** Dafür brauchst du das aktuelle. Deine anderen Geräte werden abgemeldet.
- **Zwei-Faktor-Anmeldung** und **Passkeys:** schützen deinen Zugang, siehe unten.
- **Abmelden:** meldet dich auf allen Geräten ab.

Heller und dunkler Modus folgen der Einstellung deines Geräts.

## Zwei-Faktor-Anmeldung

![Zwei-Faktor-Anmeldung und Passkeys in den Einstellungen](../../screenshots/sign-in-protection-light-de.webp)

Mit der Zwei-Faktor-Anmeldung fragt Budgie nach dem Passwort noch einen Code aus einer Authenticator-App ab. Ein gestohlenes Passwort reicht dann nicht.

1. Wähl bei **Zwei-Faktor-Anmeldung** den Knopf **Einrichten** und gib dein Passwort ein.
2. Scann den QR-Code mit einer Authenticator-App, etwa Aegis, 2FAS oder der in deinem Passwortmanager.
3. Gib den Code ein, den die App anzeigt.
4. Speicher die Wiederherstellungscodes. Budgie zeigt sie nur einmal.

Beim Einschalten werden deine anderen Geräte abgemeldet.

Jeder Wiederherstellungscode ersetzt einmal den Code aus der App, zum Beispiel wenn dein Handy weg ist. In den Einstellungen siehst du, wie viele noch übrig sind, und kannst neue erstellen. Die alten gelten dann nicht mehr.

Nach fünf falschen Codes in Folge nimmt Budgie 15 Minuten lang keinen Code an.

## Passkeys

Mit einem Passkey meldest du dich per Fingerabdruck, Gesicht oder PIN deines Geräts an, ohne Passwort und ohne Code. Er funktioniert nur unter der Adresse deines Budgie, eine gefälschte Seite kann ihn also nicht benutzen.

Wähl **Passkey hinzufügen**, gib dein Passwort und einen Namen ein und bestätige auf deinem Gerät. Auf der Anmeldeseite steht danach der Knopf **Mit Passkey anmelden**.

Dein Passwort funktioniert weiter. Willst du auch dort einen zweiten Faktor, schalte zusätzlich die Zwei-Faktor-Anmeldung ein. Ohne sie kommt jemand, der dein Passwort kennt, weiterhin hinein.

Verlierst du ein Gerät, melde dich auf anderem Weg an und entfern seinen Passkey in den Einstellungen. Passkeys brauchen HTTPS. Kannst du keinen hinzufügen, hilft die [Fehlersuche](../admin/troubleshooting.md#passkeys-funktionieren-nicht).
