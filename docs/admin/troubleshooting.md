# Troubleshooting

First look at the state and the log:

```sh
docker compose ps
docker compose logs --tail 100 api
```

`https://<your host name>/api/health` answers with `{"status":"ok"}` when the API is running and can be reached.

## Installation

### The page does not open

- Traefik is not in the network from `TRAEFIK_NETWORK`, or the entry point has another name. Check the three `TRAEFIK_` values.
- The host name does not point to the proxy.

### "network traefik declared as external, but could not be found"

Create the network with `docker network create traefik`, or enter the name of your existing one as `TRAEFIK_NETWORK`.

### The page opens, but every action fails

Requests under `/api` do not reach the API. Open `/api/health` as shown above. With your own proxy, check the [two targets](reverse-proxy.md#what-budgie-needs-from-a-proxy).

### I sign in and land on the login page again

You use Budgie without HTTPS while `BUDGIE_COOKIE_SECURE` is `true`. The browser then does not send the cookie back. Use HTTPS, or set it to `false`.

### The API does not start: "password authentication failed"

The password in `.env` no longer matches the one in the database. Put the old one back, or change it in the database:

```sh
docker compose exec db psql -U budgie -c "ALTER USER budgie PASSWORD 'the-password-from-env'"
docker compose up -d
```

## Bank sync

### "FinTS is not set up yet"

`BUDGIE_FINTS_PRODUCT_ID` or `BUDGIE_SECRET_KEY` is missing. The message names the missing value. See [Set up bank access](bank-access.md).

### "Cannot connect to the bank's FinTS server"

The address in the directory may be outdated. Look up the current one in the help pages of your bank, remove the login and add it again with the address under **Advanced**. Accounts and transactions stay.

### "The bank rejected the login"

Check the login name and the PIN in your online banking. Do not try too often, because banks lock the access after several wrong PINs. Some banks also need the **Customer ID** under **Advanced**.

### Automatic fetching is paused

The reason is shown on the card of the bank under **Accounts**. Usually the bank wanted an approval. Fetch once by hand, then it continues. See [Bank sync](../user/bank-sync.md#automatic-fetch).

### All bank logins stopped working after a move

`BUDGIE_SECRET_KEY` is different from before. Put the old key back, or remove the logins and add them again.

## Files and receipts

### An upload stops with error 413

The reverse proxy limits the size. See [Reverse proxy and HTTPS](reverse-proxy.md#what-budgie-needs-from-a-proxy).

### The API restarts while reading a receipt

It ran out of memory. Give the container more, or set `BUDGIE_OCR_ENABLED=false`.

## Users

### Someone forgot their password

There is no reset by e-mail. Set a new one on the server; replace the username and the password:

```sh
docker compose exec api python -c "
from app.db import SessionLocal
from app.models import User
from app.security import hash_password
db = SessionLocal()
user = db.query(User).filter_by(username='alex').one()
user.password_hash = hash_password('a-new-password')
db.commit()"
```

The person should then change it under **Settings**.

### An admin lost the second factor

Other people can be helped by an admin under [Settings](users.md#lost-phone-or-passkey). If no admin can sign in, turn two-factor sign-in off on the server; replace the username:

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

This also removes the passkeys and signs the person out everywhere. The password stays.

### Passkeys do not work

- **There is no button to add one:** the browser only allows passkeys over HTTPS with a certificate it trusts.
- **The address does not match:** passkeys belong to one host name. Open Budgie under the address from `BUDGIE_HOST`, or set `BUDGIE_ORIGIN` if the address has a port.
- **The host name has changed:** old passkeys no longer work. Sign in with the password, remove them and add new ones.
- **You use the IP address:** passkeys need a host name, an IP address is not enough.

### Budgie does not accept a code

The clocks differ. The code from the app only fits if phone and server agree to within about 30 seconds. Set both to automatic time. Until then, use a recovery code.

If `BUDGIE_SECRET_KEY` has changed, codes from the app no longer work either. Sign in with a recovery code, turn two-factor sign-in off and set it up again.

## Still stuck?

[Open an issue](https://github.com/Jeansy91/budgie/issues/new/choose) with the version and the log. Remove account numbers, names and amounts first.
