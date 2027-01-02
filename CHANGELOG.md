# Changelog

All notable changes to Budgie are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html). While the version is below 1.0.0, minor releases may contain breaking changes; they are called out in the release notes.

## [Unreleased]

## [0.6.0] - 2027-01-02

**Before you update:** make a [backup](https://github.com/Jeansy91/budgie/blob/main/docs/admin/backup-and-updates.md#back-up). Coming from 0.5.0, five database migrations run when the API starts, and they only run forward: the way back to an older version is a backup from before the update.

### Added

- Two-factor sign-in and passkeys, both optional for each person under "Settings". Two-factor sign-in asks for a code from an authenticator app after the password, with ten recovery codes for a lost phone; it needs `BUDGIE_SECRET_KEY`. A passkey signs in alone, with fingerprint, face or device PIN, and needs HTTPS. Admins can reset the protection of other people. The `api` service now also gets `BUDGIE_ORIGIN`, so take over the new `docker-compose.yml` if you use passkeys with an unusual port. Adds a database migration.
- Reports: a new tab "Reports" in the overview shows the history of a category over twelve months, with the year before, the monthly budget, the average, the largest payees and a table of all figures. A second view, "Year", shows income, expenses and net of a calendar year and a table of all categories by month with totals and the change against the year before. A third view, "Fixed costs", lists the recurring payments detected from the transactions (monthly to yearly), what they cost per month, their share of the average income and lasting price changes; entries can be hidden for the household. Adds a database migration.
- Monthly and yearly budgets per category: the overview has a new tab "Budgets" with what is left, what is overspent and what has no budget, and the month view shows a bar for main categories with a budget. Spending on shared accounts counts, private accounts are shown separately. A change applies from the chosen month on. Each monthly budget can optionally carry what is left or overspent over to the next month. A yearly budget counts the spending since January and has its own list; a subcategory with one does not count in the monthly budget of its main category. Adds database migrations.
- A website and a GitHub wiki with an admin guide and a user guide in English and German, both built from `docs/`. It covers installation without Traefik, backup and restore, and resetting a forgotten password, none of which was documented before.

### Changed

- Changing the password signs the person out on all other devices.
- API: `POST /auth/login` returns `{second_factor_required, me}` instead of the user.
- Minor and patch updates of backend and frontend dependencies and GitHub Actions, fast-check 5 for the frontend tests and Inter 6 on the website. The development dependency minimatch is updated to fix three security advisories.

### Fixed

- The month view counts transactions without a category by their direction, like the history and the yearly overview, instead of netting money coming in against money going out. Income and expenses of months with such transactions in both directions can change, and with them the savings rate and the spending without a budget; the net does not change.

## [0.5.0] - 2026-12-26

### Added

- Split transactions: one transaction can be divided into shares with their own categories and descriptions. The overview, history, category filters and search count every share under its own category. Rules, the AI and transfer detection leave split transactions alone, and merging or deleting categories carries over to the shares.
- Receipts: attach PDFs and photos (up to 20 MB) to a transaction. PDFs with a text layer (for example the REWE eBon), photos and scanned PDFs are read into items; assign a category to each item and Budgie splits the transaction accordingly. The category last used for an article is proposed again. Files are stored in the database and nothing is sent anywhere. Photos and scans are read by text recognition inside the `api` container (RapidOCR, models included, telemetry of the runtime disabled), so check names and amounts; receipts attached earlier can be read with "Text auslesen". The `api` image is about 320 MB larger and needs about 1 GB of RAM while reading; set `BUDGIE_OCR_ENABLED=false` to turn it off. Adds database migrations.
- Transaction list: a clearer filter card. A month stepper starts at the current month (all months stays available), three tiles show the total, money in and money out and filter by direction, and the remaining filters (category, account, transfers) are behind one "Filter" button. Month and direction are part of the page URL.
- The transaction list and details show the logo of well-known companies (supermarkets, shops, streaming services, banks, travel and more) instead of the initials of the payee. Unknown payees keep their initials. The logos are bundled with the app, nothing is loaded from third parties; see `THIRD_PARTY_NOTICES.md` for sources and licences (the line icons from Arcticons are CC BY-SA 4.0). Card payments ("VISA ...") are recognized too, and for PayPal and similar services the merchant is read from the purpose where it is named there.
- Own payee logos: click the logo in the transaction details to upload an image (PNG, JPEG, WebP, GIF, ICO or SVG) or to have the Budgie server fetch the icon of the company's website. A logo applies to the whole household, to all payees whose name contains the chosen words, and wins over the bundled logos and the initials. App icons with their own background fill the tile. The server contacts a website only when "Fetch logo" is clicked. Images are converted to a small PNG in the browser, which also works behind a reverse proxy with a `Content-Security-Policy` such as `img-src 'self' data:`. Adds a database migration.
- Manual transactions: record cash payments and other bookings by hand with **New transaction** on the transactions page. They go to a cash account, which is created with the first entry, or to any other account, and are categorized by rules and AI unless a category is chosen. Manual transactions can be edited and deleted in their details; imported ones cannot. A bank import never treats a manual transaction as a duplicate.
- Categories can be reorganized: the "⋯" menu on the categories page moves a subcategory to another main category ("Move…") or merges a category into another one ("Merge…"). Transactions, rules, AI suggestions and the salary setting of the budget month are kept. Merging main categories moves their subcategories along and combines those with the same name. Transfer detection and the built-in AI examples keep working with moved or merged default categories.

### Changed

- The image tag `latest` now points to the newest release instead of the current `main` branch, which is published as `edge`. To keep following `main`, set `BUDGIE_VERSION=edge` in `.env` before the next update.
- The app is reorganized so that everything lives where it is used. The sidebar and the mobile tab bar show the same five entries: overview, transactions, accounts, categories and settings. The settings tiles and the sidebar tree are gone.
  - **Accounts** (new page) brings together bank connections, accounts, CSV upload and CSV templates, and Amazon and PayPal; it replaces the import page and three settings pages.
  - **Transactions** has a "to review" tab that collects uncertain AI results, order suggestions and transactions without a category. The badge on the entry counts what is waiting there. The tab replaces the "uncategorized" and "AI review" filters of the list; the hint on the overview and links with these filters lead to it.
  - **Categories** has the tabs "Categories", "Rules" and "Automation". The last one explains in which order a category is found (your rules, the learned AI, the language model) and offers retraining and sorting open transactions again.
  - **Settings** is one short page: how Budgie calculates (salary to the following month and transfer detection, switched directly; below each switch its sub-settings with their current values, the number of days at the end of the month set right there, the rest in a dialog), who uses Budgie, and your language, password and sign-out.
  - Old addresses such as `/import`, `/rules` or `/settings/...` redirect to the new place.
  - API: `GET /transactions` has the new filters `no_suggestion` and `no_order_suggestion`, and `suggested_count` of `GET /merchants` only counts suggestions on accounts visible to the user.

### Fixed

- Changing the kind (expense, income, transfer) of a main category now recomputes the budget month of the transactions.
- Importing a CSV file for a new account now also marks earlier transactions of other accounts to or from it as transfers, like a bank sync does.
- Deleting a salary category no longer blocks saving the budget month settings, and the budget month of its transactions is recomputed.
- `%`, `_` and backslashes in search texts are found literally instead of acting as wildcards.
- The app switches to the new month at midnight local time instead of UTC.
- Rules: the hint whether a rule matches treats "ß" and "ss" as equal like the rules themselves, the suggested text follows the chosen field every time the form is opened, and the rules list is laid out correctly on phones in English.
- A bank sync that waits too long for a choice of the TAN method reports this in the chosen language, and a reopened sync dialog no longer shows the previous sync.
- An order search started for one transaction no longer shows its results on the next one.
- Months outside the supported range (years 1900 to 9998) are rejected with a clear error instead of a server error.
- Large merchant exports such as Amazon's original "Your Orders.zip" no longer fail with "The file is too large". Amazon and PayPal imports accept files up to 2 GB without loading the archive into memory; bank CSV uploads keep the 10 MB limit. The message now names the limit.

## [0.4.0] - 2026-12-16

### Added

- Merchant accounts (Amazon): upload Amazon's personal data export (ZIP or order-history CSV, old and February 2026 layouts) and Budgie stores the orders and items. Bank transactions are linked to orders automatically when the order number appears in the purpose, and suggested when amount and date fit; suggestions can be confirmed or rejected, and orders can be linked by hand. The transaction details show the linked orders and items. Addresses, buyer names and tracking numbers are not stored.
- Merchant accounts (PayPal): upload PayPal's activity report (CSV, or a ZIP containing it; German and English, comma, semicolon or tab separated) on the import page; the account is created with the first upload. Bank debits are linked to the PayPal payments by the bank reference or transaction code in the purpose, and suggested by amount and date (merchant name as tie-breaker); payments funded from the PayPal balance or a card are skipped. The real merchant is shown in the transaction list (with a "via PayPal" hint, unless a custom name is set) and in the details, is found by the search, and replaces "PayPal" as the payee for the AI categorization. Confirming a link or importing a report recategorizes the affected transactions that were not categorized manually or by a rule. E-mail addresses, shipping addresses, phone numbers and notes are not stored.
- Review page for Amazon and PayPal imports: the import page shows a compact card (open suggestions and orders without a booking) that links to a separate page (`/import/review/<id>`). There all suggestions can be confirmed or rejected, "Confirm all unambiguous" skips suggestions where several bookings fit the same order, and orders and payments without a booking list their candidate bookings (including the ambiguous cases automatic matching skips) and a search to find the booking by hand.
- Property-based tests with fast-check for the frontend helpers (formatting, month arithmetic, sync progress, sync summary, sync steps, colors).

### Fixed

- Automatic fetching now works for banks that use PIN-only FinTS without selectable TAN methods (for example ING). Before, every automatic run paused with "manual fetch required", and every manual sync was treated as a reset of the TAN choice. Existing connections of such banks are fixed by their next successful manual sync.
- Default start dates of a sync no longer reach back further than 89 days and are based on the last sync, not only on the last booking, so quiet accounts do not trigger TAN requests for old date ranges. A start date chosen by hand is used as entered.

### Changed

- The settings are now an overview with one sub-page per area (accounts, transfers, shops & payment services (Amazon, PayPal), budget month, AI categorization, CSV templates, household users, my account). The tiles show a short status, and the sidebar shows the sub-pages as a tree while a settings page is open. Counters in the sidebar show uncategorized transactions, open merchant suggestions and AI results to review.
- New account detail page (**Settings → Accounts → account**): rename the account, choose who can see it, delete it with an inline confirmation, and see its balance, transaction count and the bank connection it uses. This replaces the inline editor of the account list.
- Custom CSV templates moved from the import page to the settings (**Settings → CSV templates**).
- The Amazon import no longer needs a separate step to create the merchant account: it is created with the first upload, like the PayPal account.
- While a bank sync runs, a compact card shows the account being fetched, a progress bar and a cancel button.
- The login hint of a bank connection is shown as a masked value ("Login ••••1234").
- The hint for turning on automatic fetching is shown until a manual sync stored the bank settings, whatever the bank's TAN method.
- Frontend linting uses ESLint 10; minor and patch updates of backend and frontend dependencies, the Python base image and GitHub Actions.
- CI pulls the PostgreSQL test database, BuildKit and the Docker base images through Google's Docker Hub mirror (`mirror.gcr.io`), so builds no longer fail on Docker Hub's pull rate limit.

## [0.3.0] - 2026-11-27

### Added

- Transfers between own accounts are detected automatically: a transaction whose counterparty IBAN belongs to another account of the household, or to an additional own account (name and IBAN) entered in the settings, is assigned to the transfer category. Detection runs before rules and AI and never overrides manual assignments; existing transactions are backfilled on upgrade. CSV exports without counterparty IBAN are not affected.
- A "Hide transfers" switch on the transactions page (on by default) and a "Mark as transfer" quick action in the transaction details.
- Transactions can get a custom name (for example what was bought in an Amazon payment). It is shown in the transaction list and the detail view and is included in the search; the bank's original payee and purpose stay unchanged. The search now also covers notes.

### Changed

- The result of a bank sync is now a compact summary: totals at the top, one line per account with new transactions, and accounts without anything new grouped behind a toggle. With many accounts, the account list of a bank login collapses to a count.
- The import and settings pages use the full width of wide screens. On the import page the bank sync and the CSV upload sit side by side; settings cards flow into columns.
- The account list in the settings is grouped by bank and shows one compact row per account (IBAN, transactions, visibility, balance). Name and visibility are edited inline on demand.
- The import page keeps compact cards: fetching transactions (PIN, TAN, progress, result), automatic fetching, adding, changing the TAN method and removing a bank login, and mapping the columns of an unknown CSV file now open in dialogs (bottom sheets on phones) instead of expanding inline. Each bank login has a "Fetch transactions" button and a more-actions menu, Amazon and PayPal are compact cards in two columns with a "to review" pill, and the account tiles are replaced by one line with the account count and links to the account and CSV template settings.

## [0.2.0] - 2026-11-27

### Added

- Automatic FinTS fetch per bank login (opt-in): every 6, 12 or 24 hours a background scheduler fetches new transactions through the normal import path. The PIN is stored encrypted only while it is enabled. It never waits for a TAN: if the bank asks for one, automatic fetching pauses until the next manual sync. New setting `BUDGIE_FINTS_AUTO_SYNC`.
- Rules can match on the sender (incoming transactions only) or the recipient (outgoing transactions only). The existing payee field still matches both directions and is labelled accordingly.
- CI runs linters (ruff, mypy, prettier, eslint) and tests with coverage reports, and scans the container images with Trivy on every pull request and push.
- CodeQL, dependency review and OpenSSF Scorecard workflows, a CODEOWNERS file and pre-commit hooks.
- CI, CodeQL and OpenSSF Scorecard badges in the README and a "Security tooling" section in the security policy.

### Changed

- The app uses the full width of wide screens: content grows up to 1920px and is centred next to the sidebar. On wide screens the monthly overview shows the category breakdown, income and the 12-month chart side by side. Settings and import keep a readable maximum width.
- Backend dependencies are hash-locked with pip-compile (`requirements.in` and `requirements-dev.in` are the sources) and installed with `--require-hashes` in the Dockerfile and CI. The workflow is documented in the contributing guide.
- Docker base images are pinned by digest.
- CodeQL configuration moved to `.github/codeql/codeql-config.yml` and ignores the Alembic revision files, whose module variables are read by Alembic.
- Log output no longer contains IBANs.
- Fixed CodeQL findings: side effects in test assertions, unused imports and an unused variable.
- All GitHub Actions are pinned to commit SHAs, and workflows run with least-privilege permissions.
- Contributing guide and pull request template list the new lint and test commands.
- Dependabot now keeps GitHub Actions, Python and npm dependencies and Docker base images up to date.
- CI uses the latest major versions of all GitHub Actions.
- The license copyright holder is now Jeansy91.
- Runtime images no longer ship pip, setuptools and wheel (backend) or npm, npx and corepack (frontend), and apply pending OS package updates at build time. This clears the Trivy findings in the base images.
- Frontend runs on Node.js 26 (Active LTS) in the container image and in CI.
- Frontend upgraded to SvelteKit 3 with `@sveltejs/adapter-node` 6, `@sveltejs/vite-plugin-svelte` 7, Vite 8 and TypeScript 6. SvelteKit is configured in `vite.config.ts`, `$lib` imports became `#lib` imports, and the `cookie` dependency is updated (fixes the Dependabot security alerts).
- Minor and patch updates of backend (FastAPI, SQLAlchemy, cryptography) and frontend dependencies.
- Dependabot ignores major TypeScript updates until SvelteKit, svelte-check and typescript-eslint support TypeScript 7.

### Fixed

- Segmented controls give their labels more room: segments share an equal width sized by the widest label, and the active segment no longer clips its bold label.

## [0.1.0] - 2026-11-19

First public release.

### Added

- Bank sync via FinTS/HBCI with a built-in bank directory, TAN mechanism and TAN medium selection, app approval (decoupled TAN) and classic TAN entry. The PIN is never stored.
- CSV import with automatic detection for ING, Sparkasse, Volksbank/Raiffeisenbank, DKB, comdirect, Commerzbank, Deutsche Bank and N26, plus reusable column mappings for any other bank. Duplicates are detected across FinTS and CSV.
- Local categorization with a scikit-learn classifier that retrains on every correction, and optional fallback to a local language model via Ollama.
- Rules (contains, equals, starts with, regex) that take precedence over the classifier.
- Transaction detail view with all fields delivered by the bank, notes, category and budget month changes, and rule creation.
- Budget month: salary paid at the end of a month counts towards the following month.
- Multi-user households with shared or private accounts and 14 editable default main categories with subcategories.
- German and English user interface, light and dark mode, mobile layout.
- Prebuilt `linux/amd64` images on GHCR (`budgie-api`, `budgie-web`) and a Docker Compose setup for Traefik.

[Unreleased]: https://github.com/Jeansy91/budgie/compare/v0.6.0...HEAD
[0.6.0]: https://github.com/Jeansy91/budgie/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/Jeansy91/budgie/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/Jeansy91/budgie/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/Jeansy91/budgie/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/Jeansy91/budgie/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/Jeansy91/budgie/releases/tag/v0.1.0
