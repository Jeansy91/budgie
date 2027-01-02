# Privacy and security

Budgie is made so that your bank data stays on your server. There is no telemetry.

## What leaves your server

| Who is contacted | When | What is sent |
|---|---|---|
| Your bank | When you fetch, or on the schedule you set | Login, PIN, your product ID and the request for transactions |
| A website you name | Only when you choose **Fetch logo** for a payee | A request for the page and its icon, from your server |
| The Ollama model library | Only when you download a model | The name of the model |

Sorting, text recognition and the language model work without the internet. The logos of known companies are part of Budgie, so no company learns that you shop there. Budgie never logs in to Amazon or PayPal.

## What is stored, and how

| Data | Storage |
|---|---|
| Transactions, notes, receipts | In the database, not encrypted. Protect the server and the backups. |
| Bank login name and customer ID | Encrypted with `BUDGIE_SECRET_KEY` |
| Banking PIN | Not stored. Only with automatic fetching, and then encrypted with the same key |
| TANs | Not stored |
| Passwords of the users | As a scrypt hash |
| Secret of the authenticator app | Encrypted with `BUDGIE_SECRET_KEY` |
| Recovery codes | As a hash |
| Passkeys | Only the public key. The private one stays on the device. |
| Amazon and PayPal exports | Only what identifies an order or payment. Addresses, e-mail addresses, phone numbers and tracking numbers are skipped. |

A stored PIN is deleted when the person turns automatic fetching off, when the login changes and when the bank rejects it. Whoever has both the database and the key could read it.

## Keep it off the internet

Budgie is meant for the home network. It has no protection against password guessing. [Two-factor sign-in](../user/settings.md#two-factor-sign-in) makes a guessed password useless, but it is off until a person turns it on. For access on the go, use a VPN such as WireGuard.

## Recommendations

- Use HTTPS, also at home, and leave `BUDGIE_COOKIE_SECURE` at `true`.
- Turn on two-factor sign-in, at least for admins.
- Use long random values for `POSTGRES_PASSWORD` and `BUDGIE_SECRET_KEY`.
- Store the key and the database backup in different places.
- Keep up with releases. Only the newest one receives security fixes.

A session lasts 30 days. **Sign out** ends the sessions of that person on all devices.

## Report a security issue

Please report it privately, as described in the [security policy](https://github.com/Jeansy91/budgie/security/policy), not as a public issue.
