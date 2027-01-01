<p align="center">
  <br>
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/badges/wordmark-dark.svg"><img src="docs/badges/wordmark.svg" height="80" alt="Budgie"></picture>
  <br><br>
</p>

<h3 align="center">A budget book for your household that sorts itself.</h3>

<p align="center">
  Self-hosted, for German bank accounts, in English and German.<br>
  It fetches transactions from your bank, sorts them with an AI that learns from your corrections<br>
  and shows what the month cost. Your bank data stays on your own server.
</p>

<p align="center">
  <a href="#quick-start"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/badges/docker-dark.svg"><img src="docs/badges/docker.svg" height="56" alt="Run with Docker"></picture></a>
  &nbsp;
  <a href="https://jeansy91.github.io/budgie/user/"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/badges/manual-dark.svg"><img src="docs/badges/manual.svg" height="56" alt="Read the manual"></picture></a>
</p>

<p align="center">
  <a href="https://jeansy91.github.io/budgie/">Website</a> &middot;
  <a href="https://jeansy91.github.io/budgie/admin/">Admin guide</a> &middot;
  <a href="https://jeansy91.github.io/budgie/user/">User guide</a> &middot;
  <a href="https://jeansy91.github.io/budgie/de/">Deutsch</a> &middot;
  <a href="https://github.com/Jeansy91/budgie/wiki">Wiki</a> &middot;
  <a href="CHANGELOG.md">Changelog</a> &middot;
  <a href="https://github.com/Jeansy91/budgie/issues/new/choose">Report a bug</a>
</p>

<p align="center">
  <a href="https://github.com/Jeansy91/budgie/releases/latest"><img src="https://img.shields.io/github/v/release/Jeansy91/budgie?sort=semver&style=flat" alt="Latest release"></a>
  <a href="https://github.com/Jeansy91/budgie/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/Jeansy91/budgie/ci.yml?branch=main&label=CI&style=flat" alt="CI"></a>
  <a href="https://scorecard.dev/viewer/?uri=github.com/Jeansy91/budgie"><img src="https://api.scorecard.dev/projects/github.com/Jeansy91/budgie/badge" alt="OpenSSF Scorecard"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/Jeansy91/budgie?style=flat" alt="License: MIT"></a>
</p>

<p align="center">
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/overview-dark.webp"><img src="docs/screenshots/overview-light.webp" width="900" alt="The monthly overview: net amount, income, expenses and expenses by category"></picture>
</p>

> [!NOTE]
> Budgie is below version 1.0. A new minor version may contain breaking changes, so read the [changelog](CHANGELOG.md) before you move to one.

*Budgie*: a budgerigar, and a budget.

## Features

<table>
<tr>
<td align="center" valign="top" width="50%">
<br>
<img src="docs/badges/feature-sources.svg" width="48" height="48" alt="">
<br><br>
<b>Straight from your bank</b>
<br><br>
Fetches from German banks via FinTS. CSV files and cash work too, without duplicates.
<br><br>
<a href="docs/user/bank-sync.md">Bank sync</a>
<br><br>
</td>
<td align="center" valign="top" width="50%">
<br>
<img src="docs/badges/feature-sorting.svg" width="48" height="48" alt="">
<br><br>
<b>Sorts itself</b>
<br><br>
An AI on your server learns from every correction. Your own rules always come first.
<br><br>
<a href="docs/user/categorization.md">Categories, rules and AI</a>
<br><br>
</td>
</tr>
<tr>
<td align="center" valign="top" width="50%">
<br>
<img src="docs/badges/feature-payments.svg" width="48" height="48" alt="">
<br><br>
<b>Knows what you bought</b>
<br><br>
Shows the items behind Amazon, the merchant behind PayPal and the lines of a receipt.
<br><br>
<a href="docs/user/amazon-and-paypal.md">Amazon and PayPal</a>
<br><br>
</td>
<td align="center" valign="top" width="50%">
<br>
<img src="docs/badges/feature-month.svg" width="48" height="48" alt="">
<br><br>
<b>The month at a glance</b>
<br><br>
Income, expenses and what is left. Salary paid at the end of a month counts for the next.
<br><br>
<a href="docs/user/overview.md">Monthly overview</a>
<br><br>
</td>
</tr>
<tr>
<td align="center" valign="top" width="50%">
<br>
<img src="docs/badges/feature-household.svg" width="48" height="48" alt="">
<br><br>
<b>For the whole household</b>
<br><br>
Everyone has a login. Accounts are shared, or visible only to the people you choose.
<br><br>
<a href="docs/admin/users.md">Household and users</a>
<br><br>
</td>
<td align="center" valign="top" width="50%">
<br>
<img src="docs/badges/feature-privacy.svg" width="48" height="48" alt="">
<br><br>
<b>Stays at home</b>
<br><br>
No cloud, no telemetry. Even the optional language model runs on your own hardware.
<br><br>
<a href="docs/admin/privacy.md">Privacy and security</a>
<br><br>
</td>
</tr>
</table>

<details>
<summary><b>Everything it can do</b></summary>
<br>

| Topic | Details |
|---|---|
| **Banks** | About 2,000 German bank codes, approval in the banking app or by TAN, [automatic fetch](docs/user/bank-sync.md#automatic-fetch) every 6, 12 or 24 hours |
| **Files** | [CSV exports](docs/user/csv-import.md) of eight banks are recognized, any other is mapped once |
| **Categories** | 14 main categories to start with, all of them editable, and one page that collects what needs you |
| **Language&nbsp;model** | [Optional](docs/admin/language-model.md), through Ollama, on a CPU or a GPU |
| **Reports** | [The history of a category](docs/user/reports.md) over twelve months, with the year before and the budget, and a year by category and month |
| **Receipts** | [PDF or photo](docs/user/receipts.md), read on your server and split by category |
| **Logos** | Known companies come with their logo, and you can add your own |
| **Transfers** | Money moved between your own accounts is not counted |
| **Display** | English and German, light and dark, on phones and computers |

</details>

## Screenshots

All screenshots show a made-up household.

<table>
<tr>
<td width="50%"><img src="docs/screenshots/transactions-light.webp" alt="The transaction list with categories, suggestions and logos"></td>
<td width="50%"><img src="docs/screenshots/transaction-detail-light.webp" alt="An Amazon payment with the items of its order"></td>
</tr>
<tr>
<td><img src="docs/screenshots/review-light.webp" alt="The page that collects what needs a decision"></td>
<td><img src="docs/screenshots/receipt-split-light.webp" alt="A supermarket receipt split into categories"></td>
</tr>
</table>

<details>
<summary><b>More screenshots</b></summary>
<br>

<table>
<tr>
<td width="50%"><img src="docs/screenshots/accounts-light.webp" alt="Accounts: bank logins, files, cash and shops"></td>
<td width="50%"><img src="docs/screenshots/bank-login-light.webp" alt="Adding a bank login"></td>
</tr>
<tr>
<td><img src="docs/screenshots/rules-light.webp" alt="Rules"></td>
<td><img src="docs/screenshots/automation-light.webp" alt="How a transaction finds its category"></td>
</tr>
<tr>
<td><img src="docs/screenshots/transactions-dark.webp" alt="The transaction list in dark mode"></td>
<td><img src="docs/screenshots/amazon-review-light.webp" alt="Matching Amazon orders with transactions"></td>
</tr>
<tr>
<td align="center"><img src="docs/screenshots/mobile-overview-light.webp" width="200" alt="The overview on a phone"></td>
<td align="center"><img src="docs/screenshots/mobile-transactions-light.webp" width="200" alt="The transactions on a phone"></td>
</tr>
</table>

</details>

## Quick start

You need a Linux server (amd64) with Docker and Compose, and [Traefik](https://traefik.io) or [another reverse proxy](docs/admin/reverse-proxy.md).

```sh
git clone https://github.com/Jeansy91/budgie.git
cd budgie
cp .env.example .env
```

Set these in `.env`:

```sh
# Letters and digits only: openssl rand -hex 24
POSTGRES_PASSWORD=replace-with-a-long-random-password
BUDGIE_HOST=budgie.example.lan
TRAEFIK_NETWORK=traefik
```

Start it:

```sh
docker compose pull
docker compose up -d
```

Open `https://<BUDGIE_HOST>` and create your household. CSV import works right away. The [first steps](docs/admin/first-steps.md) show what comes next.

> [!IMPORTANT]
> Without HTTPS, set `BUDGIE_COOKIE_SECURE=false`, otherwise nobody can sign in. Keep Budgie in your home network and use a VPN on the go.

<details>
<summary><b>Bank sync via FinTS</b></summary>
<br>

1. Register a product ID with the Deutsche Kreditwirtschaft. It is free and open to individuals: [hbci-zka.de/register](https://www.hbci-zka.de/register/prod_register.htm). Set it as `BUDGIE_FINTS_PRODUCT_ID`.
2. Create a key with `openssl rand -base64 32` and set it as `BUDGIE_SECRET_KEY`. It encrypts stored bank logins, so keep it safe.
3. Run `docker compose up -d` and add your bank under **Accounts › Add › Bank login**.

Budgie was built for ING first. The tests use a simulated bank, so reports about other banks are welcome. Details: [set up bank access](docs/admin/bank-access.md).

</details>

<details>
<summary><b>Image tags</b></summary>
<br>

| Tag | Contents |
|---|---|
| `latest` | the newest release |
| `0.5.0` | that exact release |
| `0.5` | patch releases of 0.5 |
| `edge` | the current `main` branch |
| `sha-89f1785` | a specific commit |

`BUDGIE_VERSION` in `.env` selects the tag. The images are published at `ghcr.io/jeansy91/budgie-api` and `ghcr.io/jeansy91/budgie-web`.

</details>

<details>
<summary><b>Configuration</b></summary>
<br>

| Variable | Default | Meaning |
|---|---|---|
| `BUDGIE_FINTS_PRODUCT_ID`, `BUDGIE_SECRET_KEY` | unset | required for the bank sync |
| `BUDGIE_FINTS_AUTO_SYNC` | `true` | allow automatic fetching |
| `BUDGIE_AI_AUTO_THRESHOLD` | `0.6` | confidence from which the AI assigns a category itself |
| `BUDGIE_OCR_ENABLED` | `true` | read receipt photos, needs about 1 GB of memory at times |
| `BUDGIE_OLLAMA_URL` | unset | turns on the language model |

All of them: [configuration](docs/admin/configuration.md).

</details>

<details>
<summary><b>Updates and backups</b></summary>
<br>

Database changes only run forward, so back up before you update:

```sh
docker compose exec -T db pg_dump -U budgie -Fc budgie > budgie-$(date +%F).dump
docker compose pull
docker compose up -d
```

How to restore: [backup and updates](docs/admin/backup-and-updates.md).

</details>

<details>
<summary><b>Language model (optional)</b></summary>
<br>

```sh
docker compose --profile ai up -d
docker compose exec ollama ollama pull qwen2.5:7b
# set BUDGIE_OLLAMA_URL=http://ollama:11434 in .env, then
docker compose up -d api
```

It needs about 6 to 8 GB of memory. The Compose file runs it on the CPU, a [graphics card](docs/admin/language-model.md#use-a-graphics-card) is optional. More: [local language model](docs/admin/language-model.md).

</details>

## Privacy

Sorting, text recognition and the language model run on your server. There is no telemetry. Budgie contacts others only for this:

| Who | When | What is sent |
|---|---|---|
| Your bank | when you fetch, or on your schedule | your login, PIN and product ID |
| A website you name | only for **Fetch logo** | a request for the page and its icon |
| The Ollama library | only when you download a model | the name of the model |

Your PIN is not stored unless you turn on automatic fetching, and then it is encrypted. Budgie never logs in to Amazon or PayPal. More: [privacy and security](docs/admin/privacy.md).

## Planned

More reports. Monthly and yearly budgets per category, the history of a category over twelve months and the yearly overview already exist, see the [roadmap](docs/ARCHITECTURE.md#roadmap).

## Documentation

- [Admin guide](docs/admin/index.md) and [user guide](docs/user/index.md), German in [docs/de](docs/de/admin/index.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Changelog](CHANGELOG.md)

## Contributing

Contributions are welcome, see [CONTRIBUTING.md](CONTRIBUTING.md). It also explains the development setup and the tests.

## Security

Please report security issues privately as described in [SECURITY.md](SECURITY.md).

## Support

Budgie is free. If it is useful to you, you can support its development.

<a href="https://ko-fi.com/jeansy91"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/badges/kofi-dark.svg"><img src="docs/badges/kofi.svg" height="56" alt="Support on Ko-fi"></picture></a>

## License

Budgie is released under the [MIT License](LICENSE). The bundled company logos come from third parties under their own licences (some of them CC BY-SA 4.0), see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Budgie is not affiliated with any bank or company named here. Use it at your own risk.
