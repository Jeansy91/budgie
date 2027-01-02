# Fehlerbehebung

Schau zuerst auf den Zustand und ins Log:

```sh
docker compose ps
docker compose logs --tail 100 api
```

`https://<dein Hostname>/api/health` antwortet mit `{"status":"ok"}`, wenn die API läuft und erreichbar ist.

## Installation

### Die Seite öffnet sich nicht

- Traefik hängt nicht im Netzwerk aus `TRAEFIK_NETWORK`, oder der Entrypoint heißt anders. Prüf die drei `TRAEFIK_`-Werte.
- Der Hostname zeigt nicht auf den Proxy.

### „network traefik declared as external, but could not be found“

Leg das Netzwerk mit `docker network create traefik` an, oder trag den Namen deines vorhandenen als `TRAEFIK_NETWORK` ein.

### Die Seite öffnet sich, aber jede Aktion schlägt fehl

Anfragen unter `/api` kommen nicht bei der API an. Ruf `/api/health` wie oben auf. Prüf bei einem eigenen Proxy die [zwei Ziele](reverse-proxy.md#was-budgie-von-einem-proxy-braucht).

### Ich melde mich an und lande wieder auf der Anmeldeseite

Du nutzt Budgie ohne HTTPS, während `BUDGIE_COOKIE_SECURE` auf `true` steht. Der Browser schickt das Cookie dann nicht zurück. Nimm HTTPS oder setz den Wert auf `false`.

### Die API startet nicht: „password authentication failed“

Das Passwort in der `.env` passt nicht mehr zu dem in der Datenbank. Setz das alte wieder ein, oder ändere es in der Datenbank:

```sh
docker compose exec db psql -U budgie -c "ALTER USER budgie PASSWORD 'das-passwort-aus-der-env'"
docker compose up -d
```

## Bankabruf

### „FinTS ist noch nicht eingerichtet“

`BUDGIE_FINTS_PRODUCT_ID` oder `BUDGIE_SECRET_KEY` fehlt. Die Meldung nennt den fehlenden Wert. Siehe [Bankzugriff einrichten](bank-access.md).

### „Keine Verbindung zum FinTS-Server der Bank“

Die Adresse im Verzeichnis kann veraltet sein. Such die aktuelle in der Hilfe deiner Bank, entfern den Zugang und leg ihn mit der Adresse unter **Erweitert** neu an. Konten und Buchungen bleiben.

### „Die Bank hat die Anmeldung abgelehnt“

Prüf Anmeldename und PIN in deinem Online-Banking. Probier nicht zu oft, denn Banken sperren den Zugang nach mehreren falschen PINs. Manche Banken brauchen außerdem die **Kunden-ID** unter **Erweitert**.

### Der automatische Abruf pausiert

Der Grund steht unter **Konten** an der Karte der Bank. Meist wollte die Bank eine Freigabe. Ruf einmal von Hand ab, dann geht es weiter. Siehe [Bankabruf](../user/bank-sync.md#automatischer-abruf).

### Nach einem Umzug funktioniert kein Bankzugang mehr

`BUDGIE_SECRET_KEY` ist anders als vorher. Setz den alten Schlüssel wieder ein, oder entfern die Zugänge und leg sie neu an.

## Dateien und Belege

### Ein Upload bricht mit Fehler 413 ab

Der Reverse Proxy begrenzt die Größe. Siehe [Reverse Proxy und HTTPS](reverse-proxy.md#was-budgie-von-einem-proxy-braucht).

### Die API startet beim Lesen eines Belegs neu

Der Arbeitsspeicher hat nicht gereicht. Gib dem Container mehr, oder setz `BUDGIE_OCR_ENABLED=false`.

## Nutzer

### Jemand hat das Passwort vergessen

Ein Zurücksetzen per E-Mail gibt es nicht. Setz auf dem Server ein neues; ersetz Nutzername und Passwort:

```sh
docker compose exec api python -c "
from app.db import SessionLocal
from app.models import User
from app.security import hash_password
db = SessionLocal()
user = db.query(User).filter_by(username='alex').one()
user.password_hash = hash_password('ein-neues-passwort')
db.commit()"
```

Die Person sollte es danach unter **Einstellungen** ändern.

### Ein Admin hat den zweiten Faktor verloren

Anderen Personen hilft ein Admin unter [Einstellungen](users.md#handy-oder-passkey-verloren). Kommt kein Admin mehr hinein, schalte die Zwei-Faktor-Anmeldung auf dem Server aus; ersetz den Nutzernamen:

```sh
docker compose exec api python -c "
from app.db import SessionLocal
from app.models import User
from app.protection import remove_protection
db = SessionLocal()
user = db.query(User).filter_by(username='alex').one()
remove_protection(db, user)
db.commit()"
```

Das entfernt auch die Passkeys und meldet die Person überall ab. Das Passwort bleibt.

### Passkeys funktionieren nicht

- **Der Knopf zum Hinzufügen fehlt:** Der Browser erlaubt Passkeys nur über HTTPS mit einem Zertifikat, dem er vertraut.
- **Die Adresse passt nicht:** Passkeys gehören zu einem Hostnamen. Öffne Budgie unter der Adresse aus `BUDGIE_HOST`, oder setz `BUDGIE_ORIGIN`, wenn die Adresse einen Port hat.
- **Der Hostname hat sich geändert:** Alte Passkeys gelten nicht mehr. Melde dich mit dem Passwort an, entfern sie und leg neue an.
- **Du nutzt die IP-Adresse:** Passkeys brauchen einen Hostnamen, eine IP-Adresse reicht nicht.

### Budgie nimmt den Code nicht an

Die Uhren gehen auseinander. Der Code aus der App passt nur, wenn Handy und Server auf etwa 30 Sekunden übereinstimmen. Stell beide auf automatische Uhrzeit. Nimm bis dahin einen Wiederherstellungscode.

Hat sich `BUDGIE_SECRET_KEY` geändert, gelten Codes aus der App auch nicht mehr. Melde dich mit einem Wiederherstellungscode an, schalte die Zwei-Faktor-Anmeldung aus und richte sie neu ein.

## Es klemmt noch immer?

[Öffne ein Issue](https://github.com/Jeansy91/budgie/issues/new/choose) mit Version und Log, gern auf Deutsch. Entfern vorher Kontonummern, Namen und Beträge.
