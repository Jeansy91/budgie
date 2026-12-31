# Kategorien, Regeln und KI

Jede Buchung gehört zu einer Unterkategorie, etwa *Lebensmittel › Supermarkt*. Budgie sucht sie in einer festen Reihenfolge.

## So entscheidet Budgie

1. **Deine eigene Wahl** bleibt immer bestehen.
2. **Umbuchungen** zwischen eigenen Konten werden an der IBAN erkannt.
3. **Regeln**, die du angelegt hast. Die höchste Priorität gewinnt.
4. **Die gelernte KI** ordnet zu, wenn sie sich zu mindestens 60 % sicher ist. Sonst macht sie einen Vorschlag.
5. **Das Sprachmodell** schaut sich an, was noch unklar ist, falls dein Admin es [eingeschaltet](../admin/language-model.md) hat.

Den aktuellen Stand siehst du unter **Kategorien › Automatik**.

![Der Reiter Automatik](../../screenshots/automation-light-de.webp)

## „Zu prüfen“ abarbeiten

**Buchungen › Zu prüfen** sammelt alles, was dich braucht:

- **KI ist unsicher:** Wähl **Passt**, wenn die Kategorie stimmt, sonst **Ändern**.
- **Bestellung zuordnen:** Vorschläge für [Amazon und PayPal](amazon-and-paypal.md).
- **Noch ohne Kategorie:** Wähl eine aus.

![Die Seite Zu prüfen](../../screenshots/review-light-de.webp)

## Wie die KI lernt

Jede Kategorie, die du änderst oder bestätigst, ist ein Beispiel. Wenige Sekunden später trainiert Budgie neu und schaut sich die offenen Buchungen noch einmal an. Typische deutsche Empfänger kennt es von Anfang an.

Das passiert auf deinem Server und nur mit den Daten deines Haushalts.

Liegt die KI bei einem Empfänger immer wieder daneben, leg eine Regel an.

**Jetzt sortieren** im Reiter Automatik nimmt sich Buchungen ohne Kategorie und unbestätigte Zuordnungen der KI noch einmal vor. **Neu trainieren** startet das Training von Hand, das brauchst du selten.

## Regeln

Eine Regel vergibt immer dieselbe Kategorie. Das passt für Miete, Versicherungen oder Abos.

![Die Regeln](../../screenshots/rules-light-de.webp)

Am schnellsten geht es aus einer Buchung heraus: Öffne sie und wähl **Regel aus dieser Buchung erstellen**. Budgie trägt den Empfänger ein und zeigt, ob die Regel passt.

Unter **Kategorien › Regeln** legst du eine von Grund auf an:

| Teil | Möglichkeiten |
|---|---|
| **Feld** | Empfänger oder Sender, Empfänger (Ausgang), Sender (Eingang), Verwendungszweck, Name oder Zweck |
| **Bedingung** | enthält, ist genau, beginnt mit, passt zu Regex |
| **Text** | Zum Beispiel `REWE`. Groß- und Kleinschreibung ist egal. |
| **Kategorie** | Wohin die Buchung kommt |
| **Priorität** | Passen mehrere Regeln, gewinnt die höchste Zahl |

**Auf offene Buchungen anwenden** lässt die Regeln über alles laufen, was keine Kategorie hat. **Alles neu berechnen** prüft auch frühere Zuordnungen durch Regeln. Deine eigenen bleiben in beiden Fällen.

Schaltest du eine Regel aus oder löschst sie, behalten die Buchungen ihre Kategorie.

## Kategorien ändern

Unter **Kategorien** kannst du umbenennen, hinzufügen, verschieben, zusammenlegen und löschen. Das Menü steckt hinter den drei Punkten.

![Die Kategorien](../../screenshots/categories-light-de.webp)

- **Verschieben** setzt eine Unterkategorie unter eine andere Hauptkategorie.
- **Zusammenlegen** gibt alle Buchungen und Regeln an eine andere Kategorie und entfernt diese hier. Das lässt sich nicht rückgängig machen.
- **Löschen** lässt die Buchungen ohne Kategorie zurück und entfernt die Regeln dazu. Willst du die Zuordnungen behalten, leg lieber zusammen.

Die **Art** einer Hauptkategorie entscheidet, wie sie zählt: als Ausgabe, als Einnahme oder als Umbuchung.

Die Startkategorien erscheinen für jede Person in ihrer Sprache. Benennst du eine um, sehen alle deinen Namen.
