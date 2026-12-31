# Admin guide

This guide is for the person who runs a Budgie server. It covers installing it, connecting it to your bank and keeping it healthy. How to use the app itself is in the [user guide](../user/index.md).

Budgie is a small Docker Compose stack: a web interface, an API and a PostgreSQL database, plus an optional language model. It is made for one household with a handful of people, and for your home network rather than the internet.

## Set up

1. [Installation](installation.md): Docker Compose, the `.env` file and the first start.
2. [Reverse proxy and HTTPS](reverse-proxy.md): Traefik, or another proxy.
3. [First steps](first-steps.md): create the household and get the first transactions in.
4. [Set up bank access](bank-access.md): FinTS product ID and encryption key.
5. [Household and users](users.md): logins for everyone, shared and private accounts.

## Run it

- [Configuration](configuration.md): all environment variables.
- [Local language model](language-model.md): optional help for unclear transactions.
- [Backup and updates](backup-and-updates.md)
- [Privacy and security](privacy.md): what is stored and what leaves the server.
- [Troubleshooting](troubleshooting.md)

## What you need to decide first

| Question | Simple answer |
|---|---|
| Fetch from the bank, or upload files? | CSV files work at once. For the bank sync you need a free product ID, and getting it takes some time. Start with CSV and add the sync later: Budgie recognizes what is already there. |
| Only at home, or also on the go? | Use a VPN such as WireGuard for access from outside. Do not put Budgie on the open internet, see [Privacy and security](privacy.md#keep-it-off-the-internet). |
| With a language model? | Leave it out at first. The built-in AI learns from your corrections and needs hardly any resources. |

In this guide, **Accounts**, **Categories** and **Settings** are pages of the web app, in the menu on the left (on phones at the bottom).
