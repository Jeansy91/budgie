# Haushalt und Nutzer

Ein Budgie-Server verwaltet einen Haushalt. Jede Person bekommt einen eigenen Zugang. Kategorien, Regeln und Einstellungen gehören allen.

## Person hinzufügen

Das können nur Admins.

1. Öffne **Einstellungen** und wähle unter **Wer Budgie nutzt** den Punkt **Person hinzufügen**.
2. Trag Nutzername, Name und ein Passwort mit mindestens 8 Zeichen ein.
3. Setz den Haken bei **Admin**, wenn die Person auch Nutzer verwalten soll.

Gib der Person das Passwort weiter. Sie kann es unter **Einstellungen › Passwort ändern** ändern.

## Wer darf was

| | Mitglied | Admin |
|---|---|---|
| Buchungen sichtbarer Konten sehen und bearbeiten | ja | ja |
| Kategorien, Regeln und Einstellungen ändern | ja | ja |
| Eigene Bankzugänge hinzufügen | ja | ja |
| Personen hinzufügen und löschen | nein | ja |
| Anmeldeschutz anderer zurücksetzen | nein | ja |

Private Konten anderer sieht auch ein Admin nicht automatisch.

## Gemeinsame und private Konten

Ein neues Konto ist für alle im Haushalt sichtbar. Willst du das ändern, öffne es unter **Konten**, schalte **Für alle im Haushalt sichtbar** aus und hake an, wer es sehen darf. Dich selbst kannst du nicht entfernen.

Für die anderen taucht ein privates Konto nirgends auf: nicht in der Liste, nicht in der Übersicht und nicht in der Suche. Die Übersicht jeder Person zählt also nur die Konten, die sie sieht.

Regeln und Kategorien bleiben gemeinsam. Der Text einer Regel kann verraten, wo jemand einkauft.

## Bankzugänge sind persönlich

Ein Bankzugang gehört der Person, die ihn angelegt hat. Andere sehen die Konten daraus, wenn sie gemeinsam sind, aber nicht den Zugang. Damit abrufen können sie nicht.

## Handy oder Passkey verloren

Jede Person kann ihren Zugang mit [Zwei-Faktor-Anmeldung und Passkeys](../user/settings.md#zwei-faktor-anmeldung) schützen. Sind Gerät und Wiederherstellungscodes weg, kann ein Admin helfen: Wähl **Anmeldeschutz zurücksetzen** im Menü hinter dem Namen.

Das schaltet die Zwei-Faktor-Anmeldung aus, entfernt alle Passkeys und meldet die Person überall ab. Sie meldet sich dann mit ihrem Passwort an und kann alles neu einrichten. Vergewissere dich, dass die Bitte wirklich von dieser Person kommt.

Ist der einzige Admin ausgesperrt, nimm den [Befehl auf dem Server](troubleshooting.md#ein-admin-hat-den-zweiten-faktor-verloren).

## Person löschen

Wähl **Löschen** im Menü hinter dem Namen. Das entfernt den Zugang, alle Sitzungen und die Bankzugänge der Person. Konten und Buchungen bleiben.

> [!WARNING]
> Private Konten, die nur diese Person sehen konnte, sieht danach niemand mehr. Lass sie die Konten vorher freigeben.
