# Set up bank access

Budgie talks to your bank through FinTS, the interface that German banks offer for finance software. You set two values once. After that, everyone in the household can add their own bank login.

Without these values, only the [CSV import](../user/csv-import.md) is available.

## 1. Register a product ID

Every FinTS program needs a product ID of the Deutsche Kreditwirtschaft. The registration is free and also open to private individuals:

[hbci-zka.de/register](https://www.hbci-zka.de/register/prod_register.htm)

You receive the ID by e-mail. Enter it in `.env`:

```sh
BUDGIE_FINTS_PRODUCT_ID=your-product-id
```

The ID is meant for you. Do not publish it, and do not put it into a public repository.

## 2. Create a key

Budgie stores bank logins encrypted. Create the key for that:

```sh
openssl rand -base64 32
```

```sh
BUDGIE_SECRET_KEY=the-output-of-the-command
```

> [!IMPORTANT]
> Keep this key in a safe place, apart from the database backup. Without it, stored bank logins cannot be decrypted, and everyone has to add theirs again. Transactions are not affected.

## 3. Restart

```sh
docker compose up -d
```

**Accounts › Add › Bank login** is now available. The next steps are under [Bank sync](../user/bank-sync.md).

## Which banks work

The directory contains about 2,000 bank codes with a FinTS address, among them Sparkassen, Volksbanken and Raiffeisenbanken, ING, DKB, comdirect, Commerzbank, Deutsche Bank, Postbank, Consorsbank, HypoVereinsbank and Targobank.

- Budgie was built for **ING** first. The automated tests use a simulated bank, so your bank may behave differently. [Reports](https://github.com/Jeansy91/budgie/issues/new/choose) help.
- **N26, Revolut** and other banks without FinTS only work through CSV.
- **chipTAN with a flickering graphic** is shown as a start code to type in. chipTAN QR and photoTAN images are displayed.

Addresses change now and then. If a bank cannot be reached, look for "FinTS" or "HBCI PIN/TAN" in its help pages and enter the address under **Advanced** when you add the login. You can also use the [official bank list](configuration.md#use-the-official-bank-list).

## Automatic fetching

Each person decides for their own login whether Budgie fetches in the background. This stores the PIN, encrypted with your key. If you do not want that on your server at all, set `BUDGIE_FINTS_AUTO_SYNC=false`.
