# Amazon und PayPal

Auf dem Kontoauszug steht nur „AMAZON PAYMENTS“ oder „PayPal Europe“. Lädst du deine Daten von dort hoch, zeigt Budgie, was dahintersteckt. Bei Amazon oder PayPal meldet es sich nie an.

![Eine Amazon-Zahlung mit ihrer Bestellung](../../screenshots/transaction-detail-light-de.webp)

## Amazon

1. Öffne bei Amazon [Meine Daten anfordern](https://www.amazon.de/hz/privacy-central/data-requests/preview.html), wähl **Ihre Bestellungen** und fordere die Daten an.
2. Amazon schickt eine E-Mail, meist nach einigen Tagen. Lade die ZIP-Datei herunter.
3. Öffne in Budgie **Konten › Hinzufügen › Amazon** und zieh die Datei dorthin. Entpack sie nicht.

Die Artikel stehen dann in den Details jeder Zahlung.

## PayPal

1. Öffne bei PayPal [Aktivitäten](https://www.paypal.com/myaccount/transactions/) und wähl **Herunterladen**.
2. Wähl **Alle Transaktionen**, den Zeitraum und das Format **CSV**.
3. Öffne in Budgie **Konten › Hinzufügen › PayPal** und zieh die Datei dorthin.

In der Liste steht dann der echte Händler mit dem Hinweis *über PayPal*. Auch die Suche findet ihn, und die KI nutzt ihn für die Kategorie.

## Vorschläge prüfen

Steht die Bestellnummer oder die Bankreferenz im Text der Buchung, ordnet Budgie von selbst zu. Passen nur Betrag und Datum, macht es einen Vorschlag.

Einzelne Vorschläge beantwortest du unter **Buchungen › Zu prüfen**. Sind es viele, öffne dort **Alle Zuordnungen für Amazon**:

![Amazon-Bestellungen zuordnen](../../screenshots/amazon-review-light-de.webp)

- **Alle bestätigen** nimmt alle Vorschläge auf einmal an.
- **Ohne Buchung** zeigt Bestellungen, zu denen nichts gefunden wurde. Wähl dort eine passende Buchung oder such eine.

Nicht jede Bestellung hat eine Buchung. Gutscheine zum Beispiel tauchen auf deinem Bankkonto nie auf.

Eine falsche Zuordnung löst du in den Details der Buchung mit **Zuordnung entfernen**.

## Neue Bestellungen

Wiederhol den Download ab und zu und lade die neue Datei mit **Datei hochladen** neben dem Shop hoch. Bestellungen, die schon da sind, werden aktualisiert und nicht verdoppelt.

## Was Budgie behält

Bestellnummer, Datum, Beträge, Artikel und Status, bei PayPal dazu Händler und Zahlungsquelle. Adressen, E-Mail-Adressen, Telefonnummern und Sendungsnummern werden nicht gespeichert.

Löschst du den Shop unter **Konten**, verschwinden auch seine Bestellungen und Zuordnungen. Deine Buchungen bleiben.
