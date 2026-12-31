# Erste Schritte

Nach der [Installation](installation.md) öffnest du Budgie im Browser und richtest deinen Haushalt ein.

## 1. Haushalt anlegen

Beim ersten Besuch fragt Budgie nach dem Namen des Haushalts und nach deinem eigenen Konto. Das Passwort braucht mindestens 8 Zeichen. Dieses erste Konto ist der **Admin**.

Budgie legt außerdem 14 Hauptkategorien mit Unterkategorien an, etwa Wohnen, Lebensmittel und Freizeit. Unter **Kategorien** kannst du später alle ändern.

## 2. Buchungen holen

Ein leeres Haushaltsbuch zeigt wenig. Es gibt zwei Wege:

- **CSV-Datei:** geht sofort. Exportiere die Umsätze eines Kontos in deinem Online-Banking und lade die Datei unter **Konten › Hinzufügen › CSV-Datei hochladen** hoch. Mehr unter [CSV-Import](../user/csv-import.md).
- **Bankabruf:** braucht vorher [zwei Werte in der `.env`](bank-access.md). Danach trägst du deinen Zugang unter **Konten › Hinzufügen › Bankzugang** ein. Mehr unter [Bankabruf](../user/bank-sync.md).

Am besten kombinierst du beides: die ältere Zeit einmal per CSV, danach den Bankabruf. Buchungen, die schon da sind, erkennt Budgie.

## 3. Erste Kategorien prüfen

Typische deutsche Empfänger kennt Budgie schon. Alles, wobei es unsicher ist, steht unter **Buchungen › Zu prüfen**. Geh die ersten ein, zwei Seiten durch. Budgie lernt aus jeder Antwort und sortiert den Rest neu.

Für feste Zahlungen wie die Miete lohnt sich eine Regel, siehe [Kategorien, Regeln und KI](../user/categorization.md#regeln).

## 4. Zwei Einstellungen ansehen

Unter **Einstellungen**:

- **Gehalt dem Folgemonat zuordnen** passt, wenn dein Gehalt am Monatsende kommt. Siehe [Einstellungen](../user/settings.md#gehalt-und-budgetmonat).
- **Umbuchungen automatisch erkennen** hält Geld, das zwischen deinen Konten wandert, aus Einnahmen und Ausgaben heraus. Konten, die nicht in Budgie sind, trägst du unter **Eigene Konten** ein.

## 5. Die anderen dazuholen

Leg Zugänge für die Personen in deinem Haushalt an, siehe [Haushalt und Nutzer](users.md).

## 6. Sicherung einrichten

Deine Korrekturen, Notizen und Belege gibt es nur in der Datenbank von Budgie. Richte die [Sicherung](backup-and-updates.md#sichern) ein, bevor viel Arbeit darin steckt.
