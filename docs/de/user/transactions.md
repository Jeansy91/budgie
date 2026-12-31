# Buchungen

**Buchungen** listet jede Zahlung auf, nach Tagen geordnet.

![Die Buchungsliste](../../screenshots/transactions-light-de.webp)

## Suchen und filtern

- **Monat:** mit den Pfeilen oder über die Auswahl. **Alle Monate** zeigt alles.
- **Suche:** findet Empfänger, echte Händler hinter PayPal, Verwendungszweck, eigene Namen und Notizen.
- **Alle, Eingänge, Ausgänge:** Die drei Kacheln zeigen die Summen und filtern, wenn du eine wählst.
- **Filter:** Kategorie, Konto und **Umbuchungen ausblenden**. Eine Zahl am Knopf zeigt, wie viele aktiv sind.

Nichts gefunden? **In allen Monaten suchen** schaut über den aktuellen Monat hinaus.

## Eine Zeile lesen

Unter dem Empfänger stehen die Kategorie und woher sie kommt: **manuell**, **Regel**, **KI** mit ihrer Sicherheit oder **Umbuchung**. Ein Paket steht für eine zugeordnete Bestellung, eine Büroklammer für einen Beleg.

Einen Vorschlag nimmst du mit **Übernehmen** an. Eine Zuordnung der KI bestätigst du mit dem Haken. Aus beidem lernt die KI. Die Kategorie änderst du direkt in der Zeile.

## Details

Wähl eine Zeile, um alles dazu zu sehen. Die Details öffnen sich an der Seite, auf dem Handy von unten.

![Eine Buchung mit ihren Details](../../screenshots/transaction-detail-light-de.webp)

| Bereich | Was du tun kannst |
|---|---|
| **Kategorie** | Ändern, bestätigen, **Als Umbuchung markieren** oder **Aufteilen** |
| **Zählt im Monat** | Die Buchung dem Folgemonat zurechnen oder zurückholen |
| **Belege** | PDF oder Foto anhängen, siehe [Belege und Aufteilen](receipts.md) |
| **Bestellung** oder **PayPal-Zahlung** | Was hinter der Zahlung steckt, siehe [Amazon und PayPal](amazon-and-paypal.md) |
| **Eigener Name** | Ein Name, den du wiedererkennst, etwa „Geburtstagsgeschenk Mama“. Das Original bleibt sichtbar. |
| **Notiz** | Was du dir merken willst |
| **Regel aus dieser Buchung erstellen** | Siehe [Regeln](categorization.md#regeln) |
| **Details** | Was die Bank geliefert hat: IBAN, Mandat, Referenzen und Quelle |

Betrag und Datum einer Buchung von der Bank kannst du nicht ändern. Sie bleiben so, wie die Bank sie geliefert hat.

## Logo ändern

Budgie zeigt die Logos vieler bekannter Firmen. Für andere kannst du ein eigenes setzen: Öffne die Buchung und wähl oben das Logo.

- **Bild hochladen:** PNG, JPEG, WebP, GIF, ICO oder SVG bis 5 MB.
- **Logo holen:** Trag die Website der Firma ein. Dein Budgie-Server ruft sie dafür einmal auf.

Unter **Gilt für Empfänger mit** legst du fest, bei welchen Empfängern das Logo erscheint. Es gilt für den ganzen Haushalt.

## Bargeld von Hand eintragen

**Neue Buchung** erfasst, was deine Bank nicht weiß.

![Eine Buchung von Hand eintragen](../../screenshots/new-transaction-light-de.webp)

Der erste Eintrag legt ein Konto namens **Bargeld** an. Du kannst auch ein anderes Konto wählen. Lässt du die Kategorie leer, ordnet Budgie sie zu.

Zwei Dinge sind wichtig:

- **Markiere Abhebungen als Umbuchung**, wenn du einträgst, wofür du das Bargeld ausgibst. Öffne die Abhebung und wähl **Als Umbuchung markieren**. Sonst zählt das Geld doppelt.
- **Trag Kartenzahlungen nicht vorab ein.** Deine Bank liefert sie später, und Budgie erkennt deinen Eintrag nicht als dieselbe Zahlung. Ist es passiert, lösch deinen Eintrag.

Nur von Hand erfasste Buchungen lassen sich ganz bearbeiten oder löschen.
