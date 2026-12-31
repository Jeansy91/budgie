# Bankabruf

Budgie holt deine Buchungen direkt von der Bank, über die Schnittstelle FinTS. Ist **Bankzugang** ausgegraut, muss dein Admin das erst [einrichten](../admin/bank-access.md).

## Bank hinzufügen

1. Öffne **Konten › Hinzufügen › Bankzugang**.
2. Such deine Bank nach Name, Ort, BLZ oder BIC.
3. Trag den **Anmeldenamen** ein, den du beim Online-Banking benutzt. Je nach Bank heißt er Zugangsnummer, Legitimations-ID oder VR-NetKey.
4. Wähl **Zugang speichern**.

![Einen Bankzugang hinzufügen](../../screenshots/bank-login-light-de.webp)

Unter **Erweitert** stehen die Adresse der Bank und eine eigene Kunden-ID. Das brauchst du nur, wenn deine Bank danach verlangt.

## Umsätze abrufen

1. Wähl **Abrufen** neben deiner Bank und gib deine PIN ein.
2. Beim ersten Mal fragt Budgie eventuell nach dem **TAN-Verfahren** und dem Gerät. Es merkt sich deine Wahl.
3. Bestätige die Anfrage in deiner Banking-App oder gib die TAN ein. Budgie macht dann von selbst weiter.

![Warten auf die Freigabe in der Banking-App](../../screenshots/bank-approval-light-de.webp)

Budgie ruft alle Konten dieses Zugangs ab und legt fehlende an. Beim ersten Mal bekommst du die letzten 90 Tage, danach alles seit dem letzten Abruf.

Mit **Ab Datum** kommst du weiter zurück. Viele Banken wollen dann eine weitere Freigabe, manche liefern nur einen begrenzten Zeitraum. Für ältere Buchungen ist eine [CSV-Datei](csv-import.md) der bessere Weg.

Deine PIN wird nicht gespeichert. Sie gilt nur für diesen einen Abruf.

> [!WARNING]
> Deine Bank sperrt den Zugang nach mehreren falschen PINs. Wird eine PIN abgelehnt, prüf sie zuerst in deinem Online-Banking.

## Automatischer Abruf

Budgie kann im Hintergrund abrufen, alle 6, 12 oder 24 Stunden.

1. Ruf einmal von Hand ab, damit Budgie dein TAN-Verfahren kennt.
2. Öffne das Menü hinter den drei Punkten deiner Bank und wähl **Automatischer Abruf**.
3. Wähl das Intervall, gib die PIN ein und wähl **Einschalten**.

Dafür **wird die PIN gespeichert**, verschlüsselt. Wer Zugriff auf den Server und seinen Schlüssel hat, könnte sie lesen. Willst du das nicht, ruf weiter von Hand ab. Schaltest du den automatischen Abruf aus, wird die PIN gelöscht.

### Wenn er pausiert

Ein automatischer Abruf wartet nie auf dich. In diesen Fällen pausiert er:

| Grund | Was du tust |
|---|---|
| Die Bank wollte eine TAN oder Freigabe | Einmal von Hand abrufen. Viele Banken wollen das alle paar Monate. |
| Die Bank hat die PIN abgelehnt | PIN neu eingeben. Budgie hat die alte gelöscht, damit dein Zugang nicht gesperrt wird. |
| Dein Zugang ist gesperrt | Im Online-Banking entsperren, dann einmal von Hand abrufen. |

Ist die Bank nur gerade nicht erreichbar, versucht Budgie es später von selbst noch einmal.

## Ändern oder entfernen

Im Menü hinter den drei Punkten:

- **TAN-Verfahren ändern:** Budgie fragt beim nächsten Abruf erneut.
- **Entfernen:** löscht den Zugang. Konten und Buchungen bleiben.

Der Zugang gehört nur dir. Andere im Haushalt sehen die Konten, können aber nicht mit deinem Zugang abrufen.

## Zusammen mit CSV-Dateien

Du kannst beides mischen. Eine Buchung mit gleichem Tag und gleichem Betrag, die aus der anderen Quelle schon da ist, kommt nicht noch einmal dazu.
