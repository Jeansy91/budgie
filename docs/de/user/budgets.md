# Budgets

Ein Budget legt fest, wie viel du für eine Kategorie im Monat oder im Kalenderjahr ausgeben willst. Du findest die Budgets unter **Übersicht › Budgets**. Der Monat oben funktioniert wie in der [Monatsübersicht](overview.md) und bleibt, wenn du zwischen **Monat** und **Budgets** wechselst.

## Budget hinzufügen, ändern oder entfernen

1. Wähl **Budget hinzufügen** oder den Stift neben einem Budget.
2. Such eine Ausgabenkategorie aus, eine Hauptkategorie oder eine Unterkategorie.
3. Wähl **Pro Monat** oder **Pro Jahr**.
4. Gib den Betrag ein. Budgie schlägt für ein Monatsbudget den Durchschnitt der letzten sechs Monate vor, für ein Jahresbudget die Summe der letzten zwölf Monate (sobald es zwölf Monate mit Buchungen gibt). **Übernehmen** trägt ihn ein.
5. Wähl **Speichern** oder **Budget entfernen**.

Eine Änderung gilt ab dem angezeigten Monat und ersetzt spätere Änderungen. Frühere Monate behalten ihr Budget. Alle im Haushalt dürfen Budgets ändern.

## Jahresbudgets

Ein Jahresbudget passt zu Ausgaben, die selten anfallen, zum Beispiel die Kfz-Versicherung oder der Urlaub. Es steht in einer eigenen Karte unter den Monatsbudgets, zum Beispiel **Jahresbudgets 2026**.

- Es zählt, was du von Januar bis zum angezeigten Monat ausgegeben hast, auch wenn du es erst später im Jahr anlegst. Jeder Januar beginnt bei null.
- Es hat keinen Übertrag.
- Wählst du es aus, siehst du die Buchungen der Kategorie aus allen Monaten, weil sich die Liste nicht auf ein Jahr eingrenzen lässt.
- Eine Unterkategorie mit Jahresbudget zählt nicht im Monatsbudget ihrer Hauptkategorie. So sprengt eine Zahlung einmal im Jahr nicht den Monat. An der Hauptkategorie steht dann „ohne Jahresbudgets“, wenn es solche Ausgaben gab.
- Ein Jahresbudget einer Hauptkategorie umfasst alle ihre Unterkategorien.
- Du kannst ein Budget jederzeit zwischen Monat und Jahr umstellen. Frühere Monate bleiben, wie sie waren.

## Rest in den nächsten Monat übertragen

Schalte **Rest in den nächsten Monat übertragen** ein, wenn ein Budget seinen Stand behalten soll. Der Schalter ist anfangs aus und gilt für jedes Budget einzeln.

- Was du nicht ausgibst, kommt im nächsten Monat dazu. Was du überziehst, wird abgezogen.
- Der Übertrag beginnt mit dem Monat, der beim Einschalten angezeigt wird. In diesem ersten Monat ist noch nichts übertragen.
- Das Budget zeigt dann den verfügbaren Betrag, zum Beispiel „von 295,00 €“ mit „250,00 € + 45,00 € aus dem Vormonat“. „Aus dem Vormonat“ enthält alles, was sich seit dem Beginn angesammelt hat.
- Hast du viel überzogen, kann nichts oder weniger als nichts verfügbar sein. Der Überschuss steht dann als überzogen da, auch ohne neue Ausgaben.
- Änderst du den Betrag, bleibt der Übertrag erhalten. Schaltest du ihn aus oder entfernst du das Budget, endet er. Schaltest du ihn später wieder ein, beginnt er neu.
- Ein künftiger Monat zeigt, was heute übrig ist.
- Die Budgets einer Hauptkategorie und ihrer Unterkategorien übertragen unabhängig voneinander.

Der Übertrag wird jedes Mal aus deinen Buchungen berechnet. Ordnest du eine alte Buchung einer anderen Kategorie zu oder änderst ihren Budgetmonat, ändern sich auch die folgenden Monate eines Budgets mit Übertrag.

## Die Seite lesen

- **Noch in den Monatsbudgets:** was du in diesem Monat noch nicht ausgegeben hast.
- **Überzogen:** wie viele Budgets überschritten sind, Monats- und Jahresbudgets.
- **Ohne Budget:** Ausgaben des Monats, die kein Budget abdeckt, weder ein Monats- noch ein Jahresbudget. Der Teil ohne Kategorie führt zu den Buchungen, die zu prüfen sind.

Jedes Budget hat einen Balken mit „noch“ oder „überzogen“. Wähl ein Monatsbudget aus, um die Buchungen des Monats zu sehen.

In der Monatsansicht haben Hauptkategorien mit Monatsbudget unter **Ausgaben nach Kategorie** einen kleinen Balken. Er ist ausgeblendet, solange du ein einzelnes Konto ansiehst.

## Hauptkategorien und Unterkategorien

Das Budget einer Hauptkategorie umfasst alle ihre Unterkategorien. Unterkategorien können zusätzlich ein eigenes Budget bekommen. In der Summe der Monatsbudgets zählt dann eine Hauptkategorie mit Monatsbudget einmal. Sind die Unterbudgets zusammen höher als das der Hauptkategorie mit gleichem Zeitraum, weist Budgie darauf hin.

## Was zählt

- Ausgaben auf **gemeinsamen Konten**, damit alle dieselben Zahlen sehen. Ausgaben auf privaten Konten, die du sehen darfst, stehen in einer eigenen Zeile und zählen nicht mit.
- Der **Budgetmonat**, siehe [Gehalt und Budgetmonat](settings.md#gehalt-und-budgetmonat).
- Jeder Teil einer [aufgeteilten](receipts.md) Buchung in seiner Kategorie.
- Erstattungen in einer Ausgabenkategorie verringern die Ausgaben.
- Umbuchungen zwischen deinen eigenen Konten zählen nicht.

## Wenn sich Kategorien ändern

- Eine verschobene Kategorie behält ihr Budget.
- Beim Zusammenlegen zweier Kategorien wird jeder Monat einzeln betrachtet. Sind beide Budgets Monatsbudgets oder beide Jahresbudgets, werden sie addiert, mit dem Übertrag-Schalter der Kategorie, in die du zusammenlegst. Ist eines pro Monat und eines pro Jahr, gilt das Budget der Kategorie, in die du zusammenlegst. Hat nur eine Kategorie ein Budget, gilt dieses.
- Wird eine Kategorie gelöscht, verschwindet auch ihr Budget.
- Solange eine Kategorie keine Ausgabe ist, zählt ihr Budget nicht. Stellst du sie zurück, ist es wieder da.
