# Architecture

This document describes how Budgie is structured and why. For installation and usage, see the [admin guide](admin/index.md) and the [user guide](user/index.md).

## Design goals

- **Self-hosted and private.** Budgie runs as a small Docker Compose stack. Banking data, credentials and the categorization model never leave the host.
- **Modest hardware.** Everything, including the optional language model, runs on a CPU. A GPU is optional and only speeds up the language model.
- **Small households.** Built for a handful of users sharing one household, not for multi-tenant hosting.
- **Not exposed to the internet.** The app is meant to be reached on a local network or through a VPN, behind a reverse proxy that terminates TLS.

## Stack

| Area | Choice | Rationale |
| --- | --- | --- |
| Backend | Python, FastAPI | `python-fints` and the ML ecosystem are Python |
| Bank access | `python-fints` | Most mature FinTS library, supports decoupled TAN (app approval) |
| Database | PostgreSQL 16, SQLAlchemy 2, Alembic | Reliable, good for reporting queries |
| Frontend | SvelteKit 3 + Svelte 5, `adapter-node`, client-side rendering | Lightweight, fast, works well on phones |
| Classifier | scikit-learn | Trains in seconds on a CPU |
| LLM (optional) | Ollama, 7–8B quantized model (e.g. Qwen 2.5) | Fallback for uncertain cases, about 6–8 GB RAM |

## Services

| Service | Purpose | Network |
| --- | --- | --- |
| `web` | SvelteKit UI | reverse proxy |
| `api` | FastAPI: auth, FinTS dialog, import, categorization, REST API | reverse proxy + internal |
| `db` | PostgreSQL | internal only |
| `ollama` | Local LLM (optional, Compose profile `ai`) | internal + egress for model downloads |

Only `web` and `api` are reachable through the reverse proxy. All other services live on an internal Docker network without published ports.

Background work (FinTS syncs waiting for TAN approval, retraining, LLM categorization) runs in threads inside the `api` process. The API therefore runs as exactly **one** uvicorn worker; FinTS jobs and the PIN are kept in that process's memory only.

## Data flow

```
FinTS sync / CSV import
        │
        ▼
Normalization + duplicate detection
        │
        ▼
Categorization (rules → classifier → LLM)
        │
        ├── high confidence → assigned automatically
        └── low confidence  → suggestion, shown for review
                                   │
                                   ▼
                          user correction
                                   │
                                   ▼
                    new rule / background retraining
        │
        ▼
Overview: monthly totals per category, history, budget month
```

## Code layout

Backend (`backend/app`):

- `routers/` hold the HTTP endpoints: parameters, access checks, HTTP errors and responses. Shared dependencies are in `deps.py`, request and response models in `schemas.py`.
- The domain logic lives in modules next to them (`rules.py`, `splits.py`, `transfers.py`, `categories.py`, `budget_month.py`, `budgets.py`, `category_report.py`, `recurring.py`, ...) and in the packages `importers/`, `fints/`, `ai/`, `merchants/`, `receipts/` and `logos/`.
- `assignment.py` is where the category fields of a transaction (assignment and suggestion) are set.
- `ai/service.py` has the follow-up work of categorizing, such as `categorize_with_follow_up` and `retrain_after_commit`, which starts retraining and the language model only after the commit.
- `reports.py` computes the figures of the monthly overview, `transaction_query.py` the filters and sums of the transaction list, and `serializers.py` builds responses that several routers return.
- `merchants/kinds.py` describes what differs between the merchant kinds.

Frontend (`frontend/src`): pages are in `routes/`. `lib/` is grouped by feature (`accounts/`, `transactions/`, `categories/`, `merchants/`, `payees/`, `brands/`, `settings/`), each with its components, pure helpers and their tests. `lib/ui/` holds the shared form components, `lib/i18n/` the texts, and `lib/api.ts` and `lib/types.ts` the API calls and types. `lib/merchants/kinds.ts` describes the merchant kinds for the UI.

## FinTS and banking

- FinTS with PIN/TAN. Banks are found in a bundled directory (bank code → name, BIC, FinTS address), generated from the CC0 dataset `fints-institute-db` by `backend/scripts/build_bank_directory.py`; moved addresses are corrected at load time, and the official institute list can replace it (`BUDGIE_FINTS_INSTITUTES_FILE`).
- TAN mechanisms: with app approval ("decoupled", e.g. ING, pushTAN 2.0) the user approves access in the banking app and Budgie polls until the bank continues. With chipTAN, photoTAN or smsTAN the user types the TAN. If a bank offers several mechanisms or TAN media, the sync job pauses in the state `need_choice` until the user picks one; the choice is part of the stored client state.
- Production use requires a free **FinTS product registration** with the Deutsche Kreditwirtschaft. Each installation uses its own product ID.
- Under PSD2, banks often only return the last 90 days without renewed strong customer authentication, and require it again periodically.
- Besides date, amount, payee and purpose, Budgie stores the **SEPA details** of the counterparty when the bank delivers them (IBAN, BIC, mandate reference, creditor ID, end-to-end reference). With MT940, the counterparty IBAN arrives glued to the front of the name (subfields `?31` + `?32`); Budgie splits it off. The duplicate fingerprint still uses the name as delivered, so earlier syncs remain recognized.
- **CSV import** is the second path, for older history, banks without FinTS and as a fallback. `backend/app/importers/bank_csv.py` describes each known bank layout by its header columns; unknown layouts are imported with a user-defined column mapping that can be saved per household (`csv_profiles`), recognized by a hash of the header row. ING keeps its dedicated parser.
- By default the **PIN is not stored.** It is entered for every sync and only held in memory for its duration. Only with the opt-in **automatic fetch** is it stored, encrypted (`pin_enc`), and deleted when the user turns the feature off, changes the login, or the bank rejects it. The login name and the python-fints client state (system ID, bank parameters, chosen TAN mechanism) are stored encrypted with a key derived from `BUDGIE_SECRET_KEY` (see `backend/app/crypto.py`).
- **Automatic fetch:** a single daemon thread (`backend/app/fints/scheduler.py`, started in the FastAPI lifespan, disabled with `BUDGIE_FINTS_AUTO_SYNC=false`) checks about every minute for due connections and runs them one at a time through the normal sync job with `unattended=True` (`backend/app/fints/jobs.py`). An unattended job never waits: a TAN, approval or choice request raises `AttentionRequired` and pauses the connection (`auto_sync_paused_reason`) until a manual sync succeeds. Rules for intervals (6/12/24 h, PSD2), backoff and PIN handling are in `backend/app/fints/autosync.py`.

### Duplicate detection

1. **Same fingerprint:** date, amount, payee and purpose match. Covers re-importing the same period from the same source.
2. **Different source, same day and amount:** CSV export and FinTS format payee and purpose differently. A transaction from the other source on the same day with the same amount counts as already present, counted per transaction.

### Manual transactions

`POST /transactions` creates a transaction with `is_manual = true`, no import and a random fingerprint, so equal entries on one day are all kept. Without an account it goes to the household's cash account (`Account.is_cash`), which is created on demand. Rules and the classifier run as for an import unless the user chose a category. Only manual transactions can be deleted or have their date, amount, payee and account changed; an imported one would come back with the next sync. Duplicate detection ignores them, so an entry made by hand can never hide a transaction delivered by the bank.

## Learning categorization

1. **Rules:** fixed assignments, often created from corrections, e.g. "payee contains REWE → Lebensmittel › Supermarkt". A rule matches the payee (any direction), only the recipient of outgoing transactions, only the sender of incoming ones, the purpose, or payee and purpose together.
2. **Classifier:** TF-IDF character n-grams over payee, booking text and purpose, plus structural features (direction, amount size, booking type, part of month), with logistic regression. It is trained per household from manual assignments, rule matches and a small set of built-in seed examples, and retrains in the background after corrections.
3. **LLM fallback (optional):** for low-confidence cases, Ollama receives the category list and similar, already corrected transactions as examples. The answer is constrained to existing categories with a JSON schema.

The model only learns subcategories; the main category follows from them. Fine-tuning the LLM itself is out of scope.

Category sources are tracked per transaction (`manual`, `rule`, `model`, `llm`, `transfer`, `split`). Manual assignments are never overwritten, rules override AI assignments.

## Budget month

Salary usually arrives at the end of a month but pays for the following one. Budgie stores a separate `budget_date` per transaction. Incoming salary within the last days of a month (configurable, default 7) is moved to the first of the next month. Salary is recognized by category, by payer pattern, by the booking text "Gehalt/Rente", or by recurring end-of-month payments from the same payer. Users can override the month per transaction. See `backend/app/budget_month.py`.

![Budget month settings](screenshots/settings-light.webp)

## Budgets

Monthly and yearly budgets per category (`app/budgets.py`, `/budgets`). The table `budgets` holds a history: an entry applies from `valid_from`, the first day of a month, until the next entry of the same category, and an entry without an amount ends the budget. Its `period` is `month` or `year`. Setting a budget upserts the entry of that month and deletes later ones, so a category has one active budget per month and earlier months keep their amount and period.

Spending is not stored. It comes from `reports`, so budget months, split shares, refunds and transfers count as in the overview. Only shared accounts count against a budget, so every user sees the same figures. Spending on private accounts is returned separately and only to users who can see them, and suggestions use shared accounts only.

A yearly entry is the amount for the calendar year of the shown month. What is spent is the sum from January up to and including that month (`reports.totals_by_month`), also if the entry starts later in the year, so a new year starts at zero. A yearly budget of a main category covers all its subcategories. A subcategory with a yearly budget does not count in the monthly budget of its main category, decided per month by the entry active then.

A monthly entry also holds `carry_over`, off by default. The carried amount is not stored either. For a month whose entry carries over, the run is the unbroken sequence of entries up to it that have an amount and the flag, starting at the earliest `valid_from` in it; yearly entries never carry over and so end a run. Carried is the sum over all months from that start up to, but excluding, the shown one of the amount valid then minus the spending on shared accounts then, without subcategories that had a yearly budget in that month; it can be negative. Spending for it comes from one grouped query. What is available is the amount plus the carried amount, and left, overspent and the totals use it. Recategorising an old transaction therefore changes the following months.

The totals cover monthly budgets only: a main category with a monthly budget counts once, otherwise its monthly subcategory budgets are added up. Without budget is the spending of the month that no budget covers, monthly or yearly; a budget of a main category covers everything below it. The suggested amount (`/budgets/{id}/suggestion`) is the average of the last six full months for a monthly budget, for a main category without the subcategories that have a yearly budget, and the sum of the last twelve full months for a yearly one, if there is that much data.

Only expense categories have budgets; entries of a category that becomes income or transfer are kept and ignored. Moving a category keeps its budget and deleting cascades. Merging combines the two histories month by month: amounts of the same period are added up (with the carry-over flag of the target), for different periods the entry of the target applies, and a month with only one budget keeps that one. An ignored budget is not added to an expense category.

## Reports

The history of a category (`app/category_report.py`, `GET /reports/category/{id}`) returns the twelve budget months up to the chosen one. Nothing is stored: the figures come from `reports.totals_by_month` over the accounts the user sees, so they count like the overview. A month before the first transaction on the counted accounts has no amount, neither as shown month nor as the month a year earlier. Average and comparison use finished months only, the comparison only those with data in both years. The largest payees are grouped by the name as delivered by the bank, ignoring case and surrounding whitespace.

The budget line is the monthly amount valid in each month, without carry-over, and is left out for a single account. A flag says when the bars are not fully comparable with it: spending on private accounts, or in a subcategory with a yearly budget, in a month with a line.

The yearly overview (`app/year_report.py`, `GET /reports/year`) returns, for the twelve budget months of a calendar year, every income and expense main category with its subcategories, the uncategorized lines and the sums. One grouped query reads that year and the one before, grouped by month, category and sign (`reports.totals_by_month_and_sign`). Uncategorized lines count by the sign of each single one, as in the month view and the twelve month history of the overview, so income, expenses and net per month equal its figures. A month before the first transaction on the counted accounts, or a month to come without bookings, has no amount. The comparison uses the months that are over and have data in both years, the same for every row. Both reports share these month rules (`reports.first_data_month`).

### Fixed costs

Recurring payments (`GET /reports/recurring`) are detected on request and not stored. `app/recurring.py` holds the detection as pure functions with its thresholds as constants, `app/recurring_report.py` reads the data with a fixed number of queries. Precision counts more than recall.

- **Input:** outgoing transactions of the accounts the user sees (or one of them) with a booking date in the 37 months up to the reference day, which is the end of the chosen month, at most today. Each account is judged as of its latest transaction, but never earlier than 60 days before the reference day, so the payments of an abandoned account drop out like any overdue one. Cash accounts and transfer categories are left out; a split transaction is one payment with its full amount.
- **Grouping:** by account and payee, ignoring case, spacing, punctuation, umlaut spelling and words with five or more digits. A group that is no regular series is divided by mandate, by similar amount, by equal amount and by day of the month, and each part is tried again. Parts must keep to the same day of the month.
- **Rhythm:** monthly, every two, three, four, six or twelve months, with a tolerance for weekends, holidays and short months, and one missing payment from four payments on. At least three payments, two for half-yearly and yearly ones with nearly the same amount. The series is the newest unbroken run; a longer pause starts a new one.
- **Amounts:** equal, changing for good (a new price counts from its second payment, for half-yearly and yearly ones from its first), or varying by at most 10 % with at least four payments. The latest lasting price change of the last twelve months is reported.
- **Running:** a series is left out once the next payment is overdue by more than a grace period (10 days for monthly, up to 45 for yearly).
- **Hiding:** `PUT /reports/recurring/{transaction_id}/hidden` stores the transaction in `hidden_recurring` for the household. A series is hidden if it contains such a transaction, so it stays hidden through new payments and price changes, and no payee has to be stored. Showing it removes the entries of all its transactions. An entry goes with its transaction, and no longer applies once that is older than the 37 months.

## Users and accounts

- Every user has their own login.
- Accounts and categories belong to the shared household.
- Each account is either visible to all users or only to selected members.
- Every user manages their own bank logins.

### Signing in

- **Password**, optionally followed by a **second factor** (TOTP, RFC 6238). The secret is encrypted with `BUDGIE_SECRET_KEY`; a code works once. Ten recovery codes are stored as hashes and need no key. After five wrong codes the second factor is locked for 15 minutes.
- **Passkey** (WebAuthn, discoverable, user verification required): signs in alone, because it already combines the device with a fingerprint, face or PIN. The password stays as another way in.
- Between the steps, a short-lived `budgie_challenge` cookie refers to a row in `auth_challenges`. A session starts only after the last step. WebAuthn challenges are used once.
- Passkeys are bound to the host name of `BUDGIE_ORIGIN`, or to the host name of the request (HTTPS, standard port) if it is not set.
- Changing any of this needs the current password, except removing a passkey. Admins can reset the protection of others, which also ends their sessions. Turning on the second factor or changing the password ends the other sessions of that person.

## Default categories

Categories can be changed at any time in the UI. The default categories carry a stable key (`app/seed.py`) and are shown in the user's language (English names are listed in `app/seed.py`); the database stores the German names below. Once a category is renamed it keeps the name the user typed in every language, and categories the user creates are never translated.

| Main category | Subcategories |
| --- | --- |
| Wohnen | Miete/Kredit, Nebenkosten, Strom, Gas/Heizung, Internet/Telefon, Rundfunkbeitrag, Instandhaltung |
| Lebensmittel | Supermarkt, Bäcker/Metzger, Getränke, Drogerie |
| Haushalt | Einrichtung, Geräte, Reinigung, Garten |
| Shopping | Kleidung, Elektronik, Online-Handel, Geschenke |
| Kfz und Mobilität | Tanken/Laden, Werkstatt/Wartung, Kfz-Versicherung, Kfz-Steuer, ÖPNV/Bahn, Parken/Maut |
| Versicherungen | Haftpflicht, Hausrat, Leben/BU, Rechtsschutz, Sonstige |
| Gesundheit | Apotheke, Arzt/Zuzahlung, Optiker, Sport/Fitness |
| Freizeit | Restaurant/Lieferdienst, Ausflüge/Events, Hobbys, Urlaub/Reisen |
| Abos und Medien | Streaming, Software/Apps, Zeitschriften, Mitgliedschaften |
| Kinder und Haustiere | Betreuung/Schule, Kinderbedarf, Tierbedarf/Tierarzt |
| Finanzen | Sparen/Depot, Kredittilgung, Bankgebühren, Steuern, Spenden |
| Einnahmen | Gehalt, Kindergeld, Erstattungen, Zinsen/Dividenden, Sonstige Einnahmen |
| Umbuchungen | Transfers zwischen eigenen Konten (transfers between own accounts; counted as neither income nor expense) |
| Sonstiges | Bargeld, Unkategorisiert |

**Moving and merging** (`app/categories.py`). A subcategory can be moved to another main category (`PATCH /categories/{id}` with `parent_id`; it takes over that category's kind), and a category can be merged into another one on the same level (`POST /categories/{id}/merge`). Both run in one database transaction and keep transactions, their category source, rules and AI suggestions; merging main categories moves the subcategories along and merges those with the same name. Salary categories are carried over, the budget month is recomputed and the classifier retrains. Detected transfers go to the default transfer category only while it is still of the transfer kind, otherwise to the transfer category that already holds most of them. Moved default categories keep their key, so their translation and built-in seed examples still apply.

## Merchant accounts and orders

A bank statement only says "AMAZON PAYMENTS"; a merchant account adds what was actually bought. There are two kinds: Amazon (orders) and PayPal (payments, see [PayPal](#paypal)). Both use the same tables (`MerchantAccount`, `MerchantOrder`, `MerchantOrderItem`, `TransactionOrderLink`), the same store (`store_export`) and the same matching algorithm; what differs, such as the parser and the matching clues, is described per `MerchantAccount.kind` in `app/merchants/kinds.py`. Helpers shared by the parsers (number and date parsing, header normalization, delimiter and encoding detection) live in `app/merchants/common.py`.

**Import.** The user requests their personal data from Amazon ("Request my data" → "Your Orders") and uploads the ZIP (or the order-history CSV inside it) to a merchant account. `app/merchants/amazon.py` reads the order-history files (`Retail.OrderHistory*.csv`, `Order History*.csv`), also from nested ZIPs, and optional refund files. Columns are mapped by header name, never by position, because Amazon changed the layout in February 2026 (alphabetically sorted columns, renamed headers). Delimiter, encoding, number formats (`12.99`, `1.234,56`) and date formats are detected. A simple generic CSV (order id, date, total, items) is accepted as well. Uploads of up to 2 GB (`max_merchant_upload_bytes`) are accepted; the archive is read from the spooled temporary file, not loaded into memory, and only the CSV files named above are decompressed. Those are read in memory; files above 50 MB are skipped, as is anything beyond 200 MB of CSV data per upload. Nested ZIPs are unpacked in chunks into temporary files that are removed right after reading, up to 2 GB in total. A CSV file uploaded on its own is limited to 50 MB. One CSV row is one line item; items are grouped into orders by order number. Importing the same or a newer export again updates orders by order number and replaces their items.

**Matching.** `app/merchants/matching.py` links bank transactions to orders. Only transactions whose payee or purpose matches the account's pattern (case-insensitive regex, default `amazon|amzn`) are considered.

1. *Order number* (confirmed link): the order number (`123-1234567-1234567`) appears in the purpose or payee. Wrapped purposes are searched with whitespace removed, too. This works for debits and refunds.
2. *Amount and date* (suggestion): a debit equals the order total, or the subtotal of one shipment for orders shipped in parts, to the cent, and is booked between 2 days before and 30 days after the order date. Cancelled orders and orders already fully covered by confirmed links are skipped. If several orders fit, the one closest in date is suggested; on a tie nothing is suggested.

The user confirms or rejects suggestions in the transaction details and can link an order by hand. Open suggestions show up under "to review" (`/transactions/review`), and the accounts page (`/accounts`) links each merchant account with open suggestions to its review page `/transactions/review/[merchantId]` (`MerchantReview.svelte` inside a `PageHeader`), which uses (`GET /merchants/{id}/review`, `app/merchants/review.py`): all open suggestions, with `POST /merchants/{id}/review/confirm` to confirm them in one transaction, and orders without a confirmed or suggested link inside the period covered by the household's transactions, each with candidate debits (same amount, booking window and match pattern as the matching, not yet linked, pair not rejected). `GET /merchants/{id}/orders/{order_id}/transactions` searches debits to link by hand; linking and rejecting reuse the single-link endpoints. Rejected links are kept so a pair is never suggested again. Matching runs after every order import (for all transactions of the household) and after every transaction import (`store_transactions`, only for the new ones). It never changes categories and never touches confirmed or manual links.

**What is not stored.** Only what is needed to recognize an order: order number, date, total, currency, status, payment type (for example "Visa - 1234" as Amazon names it), refunded amount and per item name, ASIN, quantity, line total and ship date. Shipping and billing addresses, buyer and gift fields and tracking numbers are skipped while parsing and never reach the database. Deleting a merchant account deletes its orders, items and links.

**Why no scraping.** Budgie does not log in to Amazon, stores no Amazon credentials and reads no email. Scraping would need the password, breaks whenever the site changes and violates the terms of use; the official data export is stable, contains everything needed and keeps the data under the user's control.

### PayPal

For payments funded by direct debit, the bank statement only says "PayPal Europe S.a.r.l. et Cie S.C.A". A PayPal merchant account (default match pattern `paypal`) adds the real merchant.

**Why no API.** PayPal's reporting API requires a business account; private accounts only get the manual activity report. So the user downloads it ("Activity" → "Download", all transactions, CSV) and uploads it on the accounts page. The account is created with the first upload. Budgie never logs in to PayPal.

**Import.** `app/merchants/paypal.py` reads the CSV (or a ZIP containing CSV files; same upload and size limits and the same ZIP handling as for Amazon). German and English headers are mapped by name through an alias table, never by position; trailing spaces, BOM, UTF-8 or cp1252, and comma, semicolon or tab delimiters are tolerated. Slash dates are read month first or day first depending on the values in the file (any unambiguous date decides) and otherwise on the header language. Numbers use the shared `parse_number` (`1.234,56` and `1,234.56`). One purchase is several rows, which are put together by the related transaction code:

- *Payment row*: merchant name, negative amount, balance impact debit (or missing), and a type that is not a known non-purchase type. Unknown types are tolerated. It becomes one `MerchantOrder` (`order_number` is the 17-character transaction code, `counterparty` the merchant name, `total` the absolute EUR amount, `payment_method` the funding source) with at most one item (the item title).
- *Bank funding row* ("Bankgutschrift auf PayPal-Konto" / "Bank Deposit to PP Account"): linked to the payment in either direction. It supplies the 13-digit bank reference that is printed on the bank statement and marks the payment as funded from the bank. The funding source column ("Zahlungsquelle" / "Payment Source") is used if present; payments of the "Zahlung im Einzugsverfahren" type count as bank funded.
- *Currency conversion rows*: ignored, except that the EUR leg of the conversion (or else the EUR funding row) gives the amount actually debited for a foreign-currency payment. Without any EUR amount, the payment keeps its foreign currency and is not matched.
- *Refund rows* (positive, linked to the payment): set `refunded`, scaled to euros for converted payments.
- Ignored: withdrawals to the bank, authorizations and memo rows, fee rows, incoming payments and everything that is not a debit.

Payments with another status than completed are stored with their status; matching skips cancelled, denied, reversed and similar ones.

**Matching.** Only transactions matching the account's pattern are considered. The booking windows are set per merchant kind (`booking_window` in `kinds.py`).

1. *Bank reference or transaction code* (confirmed link): the order's bank reference or transaction code appears in payee or purpose, also with whitespace removed for wrapped purposes. A reference shared by several payments is ambiguous and ignored.
2. *Amount and date* (suggestion): a debit equals the payment total to the cent and is booked between 1 day before and 10 days after the payment date. Payments funded from the PayPal balance or by card, cancelled payments and payments already covered by confirmed links are skipped; an unknown funding source is allowed. If several payments fit, those whose merchant name (words of 4+ letters, generic words like "GmbH" ignored) appears in the bank text win; then the closest date; a remaining tie gives no suggestion. The user confirms or rejects suggestions in the transaction details.

**Real merchant in the app.** A confirmed link to a payment with a `counterparty` makes the transaction list and the detail view show the merchant (`TransactionOut.linked_merchant`, computed with one aggregated query per page like `order_link`), unless the user set a custom name. The transaction search also matches it (an `EXISTS` subquery on confirmed links).

**AI.** `ai/service.tx_text` uses the counterparty as payee instead of the payment service, for training samples, prediction and the language model. The lookup is batched (`counterparties`). Matching runs before categorization when transactions are imported. After a PayPal import and after confirming a link, `merchants/categorize.py` lets the classifier look at the affected transactions again; manual and rule assignments are never touched, and a retrain is scheduled when such a transaction is among them because its training text changed.

**What is not stored.** Transaction code, date, merchant name, item title, EUR amount, currency, status, funding source, bank reference and refunded amount. E-mail addresses, shipping addresses, phone numbers, subjects and notes are not part of the alias table, so they are never read, let alone stored.

## Split transactions and receipts

**Data model.** `transaction_splits` holds the shares of a transaction (position, category, amount, description). `receipts` holds the files attached to a transaction, including their bytes (`data`, a deferred column that lists never load), and `receipt_items` the lines of a receipt (name, quantity, amount, category). All of them are deleted with the transaction. Amounts are signed like the transaction.

**Manual entries.** The amount of a split transaction cannot be edited unless the split is removed, for example by sending a category in the same request. If the sign of an unsplit entry changes, the totals and items of its receipts change sign with it. Deleting an entry deletes its shares and receipts.

**Shares** (`app/splits.py`). A split transaction has at least two shares that add up exactly to its amount. Its `category_source` is `split` and `category_id` is the category of the share with the largest absolute amount, so it counts as categorized. Rules, classifier, language model and transfer detection never touch it, and it is no training data. Setting a single category removes the shares; removing the split categorizes the transaction like a new one.

- The overview and its history count each share under its own category; a transaction counts once per category, however many of its shares are in it.
- The category and "uncategorized" filters of the transaction list also match shares, and split transactions are never hidden together with transfers.
- With those filters, the sums above the list and per day count only the matching shares of a split transaction, so a category's sum for a month equals its figure in the overview. Whether it is money in or out follows the sign of the whole transaction.
- Merging categories moves shares and receipt items along. Deleting a category leaves the affected shares without a category and recomputes the primary category; if no share has a category left, the shares are removed and the transaction is uncategorized.

**Receipts** (`app/receipts/`). PDF, JPEG, PNG and WebP files are accepted, recognized by their first bytes. PDFs with a text layer are read with pypdf at upload time (layout mode; if that finds nothing, plain mode, which also reads text inside form XObjects). Photos and PDFs without text go through text recognition (below). The text is parsed into merchant, date, total and items (`parse.py`: German and basic English receipts and invoices, with the REWE eBon as the reference case). `receipts.read_by` records how (`text` or `ocr`). Items are a proposal until the user applies them, which groups them by category into shares (or sets the single category as a manual assignment). The proposed category of an item is the one last applied to an article of the same name, taken only from accounts the user can see, otherwise the transaction's category.

**Text recognition** (`ocr.py`). [RapidOCR](https://github.com/RapidAI/RapidOCR) with onnxruntime on the CPU and the PP-OCRv6 small models that ship inside the Python package, so nothing is downloaded at run time.

- Images are decoded with Pillow, turned according to EXIF and shrunk to a long side of 2000 pixels. Long receipts (more than 2.2 times as tall as wide) keep up to 1280 pixels of width and are read in overlapping tiles. Photos lying on their side or upside down are recognized and turned.
- Recognized boxes are joined into printed lines from left to right, following the text direction near each line, so tilted or curled paper keeps prices with their articles. `parse.py` then repairs a few unambiguous recognition mistakes (only for recognized text, never for a PDF text layer). A price that could not be read is not made up; the sum in the review dialog shows the gap.
- Scanned PDFs: the first 5 pages are rendered with pypdfium2 (at most 200 dpi and the same working size).
- It runs while the upload request waits, one file at a time per process, with at most 4 threads, and without an open database transaction. If it fails, the file is still attached and can be read again with `POST /api/receipts/{id}/read`, as can receipts attached before this existed.
- Cost, measured on 4 CPU cores: about 2 s for an ordinary photo, about 5 s for a receipt with 60 items (the first file also loads the models, under 1 s more). The `api` process grows from about 200 MB to about 450 MB once the models are loaded and peaks near 1 GB while reading. The image is about 320 MB larger. `BUDGIE_OCR_ENABLED=false` turns it off; the models are then never loaded.
- The official onnxruntime builds collect telemetry by default and would store a device ID and send events to Microsoft. `ocr.py` (and the Dockerfile) set `ORT_DISABLE_TELEMETRY=1` before the library is loaded; a test checks that a fresh process neither writes such files nor connects anywhere.

**Privacy and safety.** Files stay in the database, so one database backup covers everything, and nothing is sent anywhere. Uploaded files are untrusted: size (`BUDGIE_MAX_RECEIPT_BYTES`, default 20 MB), pages, text length, content size including form XObjects and item count are limited, images of more than 100 megapixels are refused before they are decoded (also inside PDFs that would be rendered), the parser uses no backtracking-prone patterns, and files are served with the detected content type, `nosniff`, `no-store` and a restrictive Content Security Policy.

## Payee logos

The frontend recognizes well-known companies by the name of a transaction and shows their logo (`frontend/src/lib/brands`). Matching happens in the browser on whole words only (`match.ts`): a custom name wins, then the real merchant behind a payment service, then the payee. Behind a card prefix ("VISA ...") the name is a merchant, so some ambiguous brand names count there without a legal form or number. The purpose is free text and only read where a payment service names the merchant in it ("Ihr Einkauf bei ...") or the payee names nobody. The icons are generated into the bundle (`icons.ts`), so nothing is requested from third parties at runtime.

### Own logos

A household can set its own logo for a payee (table `payee_logos`, router `/api/payee-logos`). The key is a `pattern`: a normalized phrase that has to occur in the name as whole words; the longest matching pattern wins, and own logos come before the bundled ones. The browser matches (`frontend/src/lib/payees/payeeLogos.ts`), so `normalize()` exists in TypeScript and Python (`app/logos/normalize.py`); both test suites run `backend/tests/data/normalize_cases.json`.

**Images** are untrusted, and the server never decodes them. The browser turns an upload or a fetched icon (PNG, JPEG, WebP, GIF, ICO or SVG, up to 5 MB) into a PNG of at most 256×256 through `<img>` and a canvas (`frontend/src/lib/payees/logoImage.ts`); SVG is only ever loaded as an image, so it cannot run scripts or load anything. Source and preview are loaded from `data:` URLs, so a `Content-Security-Policy` with `img-src 'self' data:` is enough and `blob:` is not needed. The server accepts only such a PNG and validates its structure (`app/logos/images.py`): signature, chunk lengths and CRCs, size and pixel format, image data of exactly the announced length, nothing after the end, at most 300 KB; everything but the image itself (metadata) is dropped. The API serves it to the household only, with `nosniff` and a sandboxing `Content-Security-Policy`. How a tile shows an own logo is decided in the browser from its pixels (`logoLook.ts`): an image with an opaque, non-white edge (an app icon) fills the tile; others sit with a margin on white, and nearly white logos on a dark tile.

**Fetching** (`app/logos/fetch.py`) is the only feature that makes the server request an address a user typed, and the server usually sits in a home network. It runs only on "Fetch logo" and is guarded against server-side request forgery:

- `https` on port 443 only; no IP literals, names without a dot or credentials.
- For every request (the page, each of at most 5 redirects, each icon URL named by the page) the name is resolved, **all** addresses must be globally routable (IPv6 wrappers such as IPv4-mapped, 6to4, Teredo or NAT64 around private addresses are refused), and the connection goes to exactly the checked address, with the host name in the `Host` header and as TLS server name. A second DNS answer therefore cannot redirect it (DNS rebinding), and the certificate is still verified against the name.
- Proxy settings of the environment are ignored, no cookies, `User-Agent: Budgie`.
- Limits: 10 s in total, 512 KB of HTML, 1 MB per icon (also after decompression); an answer is only accepted if its first bytes are those of an image, 5 icon candidates, 2 fetches at a time per process.
- Icons named by the page are tried first, one after the other; then `/apple-touch-icon.png` and `/favicon.ico` are requested together (the apple touch icon is preferred, but gets only 1 s more once the favicon has arrived).
- The answer only tells "invalid address" (the text itself), "no logo found" or "the website does not allow automatic access", not why a host was not reached. The last one requires a 401, 403 or 429 from a host with public addresses, for the page, or for both well-known paths when the page could not be read. Such a refusal is respected, not worked around.

A deployment that can reach the internet only through an HTTP proxy cannot fetch logos; uploading still works.

## Languages

The UI is available in German (default) and English.

- **Frontend:** texts live in `frontend/src/lib/i18n/de.ts` and `en.ts`; `en.ts` is type-checked against the German keys, so a missing translation fails `npm run check`. Amounts, dates and percentages are formatted with `Intl` for the current language (English uses the browser's English region, falling back to `en-GB`).
- **Language choice:** each user stores a preference (`users.language`; `NULL` follows the browser). Before login, the language switch on the login page is remembered in the browser only.
- **Backend:** the UI sends its language in the `Accept-Language` header. API error messages, FinTS sync status texts and the names of default categories are returned in that language (`app/i18n.py`). The prompt for the optional language model stays German, because transaction texts and stored category names are German.

## Roadmap

- [x] **MVP 1:** data model, login, CSV import, categories, rules, monthly overview
- [x] **MVP 2:** FinTS sync with TAN flow (manual, with PIN entry)
- [x] **Phase 3:** classifier, review list, automatic retraining, optional Ollama fallback, budget month
- [x] **Phase 4:** budgets, reports (monthly and yearly budgets per category, the history of a category, the yearly overview and fixed costs)
- [x] Documented backup strategy for the database
- [x] Scheduled sync (opt-in per connection; the PIN is then stored encrypted)
