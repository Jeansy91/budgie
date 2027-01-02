# Configuration

All settings are environment variables in the `.env` file next to `docker-compose.yml`. After a change, run:

```sh
docker compose up -d
```

## Basics

| Variable | Default | Meaning |
|---|---|---|
| `BUDGIE_VERSION` | `latest` | Which images are pulled, see [Backup and updates](backup-and-updates.md#versions) |
| `POSTGRES_PASSWORD` | required | Password of the database |
| `BUDGIE_HOST` | required | Host name of Budgie, without `https://` |
| `BUDGIE_ORIGIN` | `https://` and the host name | Full address of the web interface. Only needed without HTTPS or with an unusual port. Passkeys are tied to it. |
| `BUDGIE_COOKIE_SECURE` | `true` | Send the session cookie over HTTPS only |
| `TRAEFIK_NETWORK` | `traefik` | Docker network of the reverse proxy |
| `TRAEFIK_ENTRYPOINT` | `websecure` | Traefik entry point |
| `TRAEFIK_TLS` | `true` | TLS on the Traefik routers |

## Bank sync

How to get these values is described under [Set up bank access](bank-access.md).

| Variable | Default | Meaning |
|---|---|---|
| `BUDGIE_FINTS_PRODUCT_ID` | empty | Your FinTS product ID. Required for the bank sync. |
| `BUDGIE_SECRET_KEY` | empty | Key that encrypts stored bank logins and the secrets of authenticator apps. Required for the bank sync and two-factor sign-in. |
| `BUDGIE_FINTS_AUTO_SYNC` | `true` | Allow automatic fetching. `false` turns it off for the whole installation. |

## Categories and AI

| Variable | Default | Meaning |
|---|---|---|
| `BUDGIE_AI_ENABLED` | `true` | The built-in AI that learns from your corrections |
| `BUDGIE_AI_AUTO_THRESHOLD` | `0.6` | From this confidence on (0 to 1) the AI assigns a category itself. Below it, it only suggests one. |
| `BUDGIE_OLLAMA_URL` | empty | Address of Ollama, for example `http://ollama:11434`. Empty means no language model. |
| `BUDGIE_OLLAMA_MODEL` | `qwen2.5:7b` | Model for unclear transactions |
| `OLLAMA_VERSION` | `latest` | Version of the Ollama image |
| `OLLAMA_MEMORY_LIMIT` | `16g` | Memory limit of the Ollama container |

A higher threshold means fewer mistakes and more to confirm by hand. A lower one means the opposite.

## Receipts

| Variable | Default | Meaning |
|---|---|---|
| `BUDGIE_OCR_ENABLED` | `true` | Read photos and scanned PDFs. The `api` container then needs about 1 GB of memory at times. |

With `false`, photos are only attached. PDFs that contain text are still read.

## Use the official bank list

With the FinTS registration you receive the official list of bank addresses (`fints_institute.csv`). It is newer than the directory that comes with Budgie. Put the file next to the Compose file and add this to `docker-compose.override.yml`:

```yaml
services:
  api:
    environment:
      BUDGIE_FINTS_INSTITUTES_FILE: /data/fints_institute.csv
    volumes:
      - ./fints_institute.csv:/data/fints_institute.csv:ro
```
