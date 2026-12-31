# Reverse proxy and HTTPS

A reverse proxy gives Budgie its host name and an HTTPS certificate. The Compose file brings the labels for Traefik. This page also shows nginx.

## What Budgie needs from a proxy

- **Its own host name**, for example `budgie.example.lan`. Budgie cannot run under a sub path such as `example.lan/budgie`.
- **Two targets:** paths under `/api` go to the service `api` (port 8000), everything else to `web` (port 3000).
- **Large uploads:** receipts can have up to 20 MB, exports from Amazon or PayPal up to 2 GB.
- **Patience of about a minute:** Budgie reads a receipt photo while the browser waits.

WebSockets are not used.

## Traefik

Set these three values in `.env` to match your Traefik:

```sh
TRAEFIK_NETWORK=traefik
TRAEFIK_ENTRYPOINT=websecure
TRAEFIK_TLS=true
```

The network has to exist (`docker network ls`), and Traefik has to be attached to it.

If your certificates come from a resolver, name it in a `docker-compose.override.yml` next to the Compose file. Docker Compose reads this file on its own, and your changes survive updates:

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

Without Traefik, publish the two ports on the server itself. `docker-compose.override.yml`:

```yaml
services:
  api:
    ports: ["127.0.0.1:8000:8000"]
  web:
    ports: ["127.0.0.1:3000:3000"]
```

The Compose file still expects the external network. Create it once with `docker network create traefik`. The Traefik labels do nothing without Traefik.

```nginx
server {
    listen 443 ssl;
    server_name budgie.example.lan;

    ssl_certificate     /etc/ssl/budgie/fullchain.pem;
    ssl_certificate_key /etc/ssl/budgie/privkey.pem;

    # nginx allows only 1 MB by default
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

If the proxy runs on another machine, replace `127.0.0.1` in the port lines with the address of the server in your home network.

## Two proxies in a row

If a second proxy, such as Nginx Proxy Manager, sits in front of Traefik, let it forward the whole host name to Traefik. The split between `/api` and the rest stays in Traefik. Check the upload limit in both.

## Without HTTPS

For a first test in your home network you can do without a certificate:

```sh
TRAEFIK_ENTRYPOINT=web
TRAEFIK_TLS=false
BUDGIE_COOKIE_SECURE=false
BUDGIE_ORIGIN=http://budgie.example.lan
```

Your password and your banking PIN then cross the network unencrypted. Do not leave it that way.
