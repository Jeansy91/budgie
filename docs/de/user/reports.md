# Auswertungen

Unter **Übersicht › Auswertungen** gibt es drei Ansichten: **Verlauf** zeigt, wie sich eine Kategorie über zwölf Monate entwickelt hat, **Jahr** zeigt alle Kategorien Monat für Monat für ein Kalenderjahr, und **Fixkosten** listet auf, was du immer wieder zahlst. Der gewählte Monat bleibt, wenn du zwischen ihnen wechselst. Hast du mehrere Konten, kannst du dir auch eines allein ansehen.

## Verlauf einer Kategorie

Der Monat oben funktioniert wie in der [Monatsübersicht](overview.md): Er ist der letzte gezeigte Monat.

Wähl eine Kategorie für Ausgaben oder Einnahmen. Eine Hauptkategorie umfasst ihre Unterkategorien. Zuerst siehst du die größte Ausgabenkategorie des Monats. Die Auswahl bleibt, wenn du den Monat wechselst.

Gezählt wird wie in der Monatsübersicht: nach Budgetmonat, bei [aufgeteilten](receipts.md) Buchungen jeder Teil in seiner Kategorie, und Erstattungen verringern die Ausgaben.

## Das Diagramm

- **Balken:** was du in einem Monat ausgegeben oder eingenommen hast. Ein gestreifter Balken ist der laufende Monat, der noch nicht vorbei ist.
- **Strich am Balken:** derselbe Monat ein Jahr davor.
- **Gestrichelte Linie:** das Monats[budget](budgets.md), das damals galt, ohne Übertrag. Bei Einnahmen, bei einem Jahresbudget oder bei einem einzelnen Konto gibt es keine.

Zeig auf einen Monat oder geh mit der Tastatur darauf, um seine Zahlen zu sehen. Wählst du ihn aus, kommst du zu seinen Buchungen. **Als Tabelle zeigen** listet alle Zahlen auf.

Ein Monat mit mehr Erstattungen als Ausgaben steht bei null. Sein Wert steht in der Tabelle.

Für Monate vor deiner ersten Buchung gibt es keine Daten, und das ist nicht dasselbe wie null.

## Durchschnitt und Vergleich

- **Durchschnitt pro Monat** zählt nur abgeschlossene Monate mit Daten.
- **Vergleich mit dem Vorjahr** addiert die abgeschlossenen Monate, für die es in beiden Jahren Daten gibt, und nennt ihre Anzahl.

## Budget und Balken können abweichen

Ein Budget zählt nur gemeinsame Konten, und eine Unterkategorie mit Jahresbudget zählt nicht im Monatsbudget ihrer Hauptkategorie. Die Balken zeigen alles, was du sehen darfst. Macht das einen Unterschied, steht ein Hinweis dabei.

## Größte Empfänger

Unter dem Diagramm stehen die fünf größten Empfänger der zwölf Monate, bei Einnahmen die größten Auftraggeber, jeweils mit ihrem Anteil an allen. Wählst du einen aus, werden seine Buchungen in dieser Kategorie gesucht. Diese Suche umfasst alle Monate und kann deshalb mehr zeigen, als das Diagramm zählt.

## Jahr

Die Jahresansicht zeigt das Jahr des gewählten Monats. Die Pfeile oben wechseln um ein Jahr, **Heute** führt zurück zum aktuellen Monat.

Oben stehen Einnahmen, Ausgaben und Saldo des Jahres, jeweils mit dem Durchschnitt pro Monat über die abgeschlossenen Monate mit Daten.

Die Tabelle listet deine Kategorien für Ausgaben und Einnahmen auf, die größten zuerst, mit einer Spalte für jeden Monat, der Summe und der Veränderung zum Vorjahr. Klapp eine Hauptkategorie auf, um ihre Unterkategorien zu sehen. Ihre eigenen Zahlen enthalten diese und das, was direkt auf der Hauptkategorie gebucht ist. Buchungen ohne Kategorie haben eine eigene Zeile: Geldeingänge zählen als Einnahmen, Abbuchungen als Ausgaben. Die letzte Zeile ist der Saldo jedes Monats.

Die Monatszellen zeigen ganze Euro. Zeig auf eine, um den genauen Betrag zu sehen. Wählst du sie aus, kommst du zu ihren Buchungen. Für Buchungen ohne Kategorie gibt es diesen Link nicht. Wählst du den Namen einer Kategorie, siehst du ihren Verlauf. Je kräftiger die Farbe einer Zelle, desto größer ist ihr Betrag im Vergleich zu den anderen Monaten derselben Zeile. Ein Strich heißt, dass es nichts oder keine Daten gibt.

Gezählt wird wie in der Monatsübersicht: nach Budgetmonat, bei aufgeteilten Buchungen jeder Teil in seiner Kategorie, Erstattungen verringern die Ausgaben, und Umbuchungen zwischen deinen Konten bleiben außen vor.

### Vergleich mit dem Vorjahr

Verglichen werden nur abgeschlossene Monate, für die es in beiden Jahren Daten gibt. So wird ein laufendes Jahr nicht an einem ganzen gemessen. Unter den drei Zahlen steht, welche Monate das sind. Die Veränderung in der Tabelle umfasst dieselben Monate und entspricht deshalb nicht dem Unterschied der beiden Jahressummen.

## Fixkosten

Die Ansicht listet deine wiederkehrenden Zahlungen auf, etwa Miete, Versicherungen und Abos, und was sie pro Monat kosten. Der Monat oben heißt: Stand am Ende dieses Monats, beim laufenden Monat heute.

Budgie erkennt diese Zahlungen an deinen Buchungen. Dabei kann es welche übersehen oder falsch einschätzen. Eine neue erscheint, sobald sie sich ein paar Mal wiederholt hat: meist nach der dritten Zahlung, bei schwankendem Betrag nach der vierten, und bei halbjährlichen und jährlichen können zwei Zahlungen mit fast gleichem Betrag genügen.

### Die Zahlen oben

- **Fixkosten pro Monat:** alle aufgelisteten Zahlungen zusammen. Seltenere Zahlungen sind auf den Monat umgerechnet, eine jährliche zählt also mit einem Zwölftel.
- **Anteil an deinen Einnahmen:** verglichen mit deinen durchschnittlichen Einnahmen in den abgeschlossenen Monaten mit Daten unter den letzten zwölf. Ohne Einnahmen fehlt diese Zahl.
- **Teurer geworden:** wie viele Zahlungen in den letzten zwölf Monaten einen höheren Preis bekommen haben.

### Die Liste

Der größte Betrag pro Monat steht oben. Jede Zeile zeigt den Namen, wie oft gezahlt wird, die Kategorie, den letzten Betrag und das Datum der letzten Zahlung. Eine dauerhafte Preisänderung der letzten zwölf Monate steht darunter, zum Beispiel „seit März 2026 2,00 € teurer“. Wählst du eine Zeile, siehst du die Buchungen dieses Empfängers.

### Was erkannt wird

- Zahlungen jeden Monat, alle zwei Monate, jedes Vierteljahr, alle vier Monate, jedes halbe Jahr und jedes Jahr. Wochenenden, Feiertage und eine einzelne fehlende Zahlung stören nicht.
- Der Betrag muss gleich bleiben, sich dauerhaft ändern oder nur wenig schwanken, wie bei einer Handyrechnung. Einkäufe, Tanken oder Essengehen mit wechselnden Beträgen bleiben außen vor. Eine Zahlung mit gleichem Betrag an einem festen Tag steht in der Liste, auch wenn sie eine Gewohnheit ist und kein Vertrag.
- Mehrere Verträge bei derselben Firma werden nach Möglichkeit auseinandergehalten.
- Eine überfällige Zahlung, etwa ein gekündigtes Abo, verschwindet aus der Liste. Ein Konto, das länger nicht abgerufen wurde, wird bis zu 60 Tage lang nach dem Stand seiner letzten Buchung beurteilt. Die Zahlungen eines Kontos, das du nicht mehr nutzt, verschwinden also nach einiger Zeit aus der Liste.
- Das Konto **Bargeld** bleibt außen vor, ebenso Umbuchungen zwischen deinen Konten. Eine [aufgeteilte](receipts.md) Buchung zählt mit ihrem vollen Betrag.

### Ausblenden

Ist eine Zeile für dich keine feste Ausgabe, wähl **Ausblenden**. Sie zählt dann nicht mehr mit, und zwar für alle im Haushalt. Du findest sie unter **Ausgeblendet** unter der Liste, dort holt **Wieder anzeigen** sie zurück. Ein privates Konto bleibt für andere unsichtbar.
