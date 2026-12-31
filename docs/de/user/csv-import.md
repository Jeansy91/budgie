# CSV-Import

Jedes Online-Banking kann Umsätze als CSV-Datei exportieren. Das ist der Weg für Banken ohne FinTS, etwa N26, und für ältere Buchungen.

## Eine Datei importieren

1. Exportiere die Umsätze eines Kontos in deinem Online-Banking als **CSV**.
2. Öffne in Budgie **Konten › Hinzufügen › CSV-Datei hochladen**.
3. Zieh die Datei dorthin. Mehrere auf einmal gehen auch.

Budgie erkennt die Bank an den Spalten und das Konto an der IBAN. Fehlt das Konto noch, legt es eins an. Steht keine IBAN in der Datei, wie bei comdirect und N26, wähl vorher unter **Importieren in** das Konto aus.

Danach siehst du, wie viele Buchungen neu sind und wie viele schon da waren. Überschneidungen machen nichts. Vorgemerkte Umsätze werden ausgelassen.

## Banken, die Budgie erkennt

ING, Sparkasse (CSV-CAMT und CSV-MT940), Volksbank und Raiffeisenbank, DKB, comdirect, Commerzbank, Deutsche Bank und N26.

## Eine andere Bank

Kennt Budgie die Spalten nicht, zeigt es die ersten Zeilen der Datei. Sag ihm einmal, welche Spalte was enthält.

![Spalten einer unbekannten Datei zuordnen](../../screenshots/csv-mapping-light-de.webp)

1. Ordne mindestens **Buchungsdatum** und **Betrag** zu. Der Betrag ist entweder eine Spalte mit Vorzeichen oder getrennt nach Soll und Haben.
2. Prüf Datums- und Zahlenformat.
3. Trag unter **Als Vorlage speichern** einen Namen ein. Dann erkennt Budgie solche Dateien künftig von selbst.
4. Wähl **Importieren**.

Vorlagen löschst du unter **Konten › Hinzufügen › CSV-Vorlagen**.

## Grenzen von CSV-Dateien

Dateien enthalten oft weniger als der Bankabruf. Im Export der ING fehlt zum Beispiel die IBAN der Gegenseite. Dann kann Budgie [Umbuchungen](settings.md#umbuchungen-zwischen-eigenen-konten) zwischen deinen Konten nicht von selbst erkennen. Eine Regel hilft.
