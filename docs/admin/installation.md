# Installation

You need about ten minutes, a Linux server with Docker and a reverse proxy.

## Requirements

- A Linux server with **Docker** and the Compose plugin. The images are built for `linux/amd64`.
- About **1 GB of free memory** while receipts are being read. Without text recognition much less is enough, see [Configuration](configuration.md#receipts).
- A **reverse proxy**. The Compose file is prepared for [Traefik](https://traefik.io). Others work too, see [Reverse proxy and HTTPS](reverse-proxy.md).
- A **host name** for Budgie, for example `budgie.example.lan`, that points to your proxy.

## Get the files

```sh
git clone https://github.com/Jeansy91/budgie.git
cd budgie
cp .env.example .env
```

You only need `docker-compose.yml` and `.env.example`, so downloading those two works as well.

## Fill in .env

These values matter for the first start:

| Variable | What to enter |
|---|---|
| `POSTGRES_PASSWORD` | A long random password, letters and digits only: `openssl rand -hex 24` |
| `BUDGIE_HOST` | The host name, without `https://` |
| `TRAEFIK_NETWORK` | The Docker network your Traefik is attached to |
| `TRAEFIK_ENTRYPOINT`, `TRAEFIK_TLS` | As in your Traefik configuration. The defaults are `websecure` and `true`. |
| `BUDGIE_COOKIE_SECURE` | `false` only if you use Budgie without HTTPS. Otherwise nobody can sign in. |

The rest can wait. All variables are listed under [Configuration](configuration.md).

> [!NOTE]
> Choose the database password before the first start. PostgreSQL only reads it when it creates the database. Changing it in `.env` later does not change it in the database.

## Start

```sh
docker compose pull
docker compose up -d
```

The API prepares the database on its first start. Then open `https://<your host name>`. Continue with [First steps](first-steps.md).

![The setup page on the first visit](../screenshots/setup-light.webp)

> [!IMPORTANT]
> Do the setup right after the start. Until then, anyone who can reach the page can create the first account.

## What is running

| Service | Purpose | Network |
|---|---|---|
| `web` | Web interface, port 3000 | reverse proxy |
| `api` | API under `/api`, port 8000 | reverse proxy and internal |
| `db` | PostgreSQL 16, data in the volume `db-data` | internal only |
| `ollama` | Language model, only with the profile `ai` | internal, and out for model downloads |

No ports are published on the host. Everything goes through the reverse proxy.

## Build the images yourself

```sh
docker compose up -d --build
```

You then need your own FinTS product ID like everyone else. The images do not contain one.
