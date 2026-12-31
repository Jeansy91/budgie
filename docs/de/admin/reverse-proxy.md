# Reverse Proxy und HTTPS

Ein Reverse Proxy gibt Budgie seinen Hostnamen und ein HTTPS-Zertifikat. Die Compose-Datei bringt die Labels für Traefik mit. Diese Seite zeigt auch nginx.

## Was Budgie von einem Proxy braucht

- **Einen eigenen Hostnamen**, zum Beispiel `budgie.example.lan`. Unter einem Unterpfad wie `example.lan/budgie` läuft Budgie nicht.
- **Zwei Ziele:** Pfade unter `/api` gehen an den Dienst `api` (Port 8000), alles andere an `web` (Port 3000).
- **Große Uploads:** Belege dürfen bis zu 20 MB haben, Exporte von Amazon oder PayPal bis zu 2 GB.
- **Etwa eine Minute Geduld:** Budgie liest ein Belegfoto, während der Browser wartet.

WebSockets werden nicht verwendet.

## Traefik

Trag diese drei Werte passend zu deinem Traefik in die `.env` ein:

```sh
TRAEFIK_NETWORK=traefik
TRAEFIK_ENTRYPOINT=websecure
TRAEFIK_TLS=true
```

Das Netzwerk muss es schon geben (`docker network ls`), und Traefik muss darin hängen.

Kommen deine Zertifikate von einem Resolver, nenn ihn in einer `docker-compose.override.yml` neben der Compose-Datei. Docker Compose liest diese Datei von selbst, und deine Änderungen überstehen Updates:

```yaml
services:
  api:
    labels:
      - traefik.http.routers.budgie-api.tls.certresolver=letsencrypt
  web:
    labels:
      - traefik.http.routers.budgie-web.tls.certresolver=letsencrypt
```

## nginx

Ohne Traefik öffnest du die beiden Ports auf dem Server selbst. `docker-compose.override.yml`:

```yaml
services:
  api:
    ports: ["127.0.0.1:8000:8000"]
  web:
    ports: ["127.0.0.1:3000:3000"]
```

Die Compose-Datei erwartet weiterhin das externe Netzwerk. Leg es einmal mit `docker network create traefik` an. Die Traefik-Labels bewirken ohne Traefik nichts.

```nginx
server {
    listen 443 ssl;
    server_name budgie.example.lan;

    ssl_certificate     /etc/ssl/budgie/fullchain.pem;
    ssl_certificate_key /etc/ssl/budgie/privkey.pem;

    # nginx erlaubt von sich aus nur 1 MB
    client_max_body_size 2g;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_read_timeout 120s;

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
    }
    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

Läuft der Proxy auf einem anderen Rechner, ersetz `127.0.0.1` in den Port-Zeilen durch die Adresse des Servers in deinem Heimnetz.

## Zwei Proxys hintereinander

Steht vor Traefik noch ein zweiter Proxy, etwa der Nginx Proxy Manager, lass ihn den ganzen Hostnamen an Traefik weiterleiten. Die Aufteilung in `/api` und den Rest bleibt bei Traefik. Prüf das Upload-Limit in beiden.

## Ohne HTTPS

Für einen ersten Test im Heimnetz geht es ohne Zertifikat:

```sh
TRAEFIK_ENTRYPOINT=web
TRAEFIK_TLS=false
BUDGIE_COOKIE_SECURE=false
BUDGIE_ORIGIN=http://budgie.example.lan
```

Dein Passwort und deine Banking-PIN gehen dann unverschlüsselt durchs Netz. Lass es nicht dabei.
