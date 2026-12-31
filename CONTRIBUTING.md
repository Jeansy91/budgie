# Contributing to Budgie

Thanks for your interest in Budgie! Bug reports, ideas and pull requests are welcome.

## Before you start

- **Bugs and feature requests:** open an issue using one of the templates. For larger changes, please open an issue first so we can agree on the approach before you invest time.
- **Security issues:** do **not** open a public issue. Follow [SECURITY.md](SECURITY.md) instead.
- **Never include real banking data** in issues, pull requests, test fixtures or screenshots: no IBANs, account numbers, login names, PINs, TANs, balances or transaction texts from real accounts. Use obviously fake data such as `DE89 3704 0044 0532 0130 00` and "REWE Markt GmbH".

## Development setup

Requirements: Python 3.13, Node.js 26 and a PostgreSQL 16 database.

```bash
# Backend
cd backend
python -m venv .venv && . .venv/bin/activate
pip install --require-hashes -r requirements-dev.txt
export BUDGIE_DATABASE_URL=postgresql+psycopg://budgie:budgie@localhost:5432/budgie BUDGIE_COOKIE_SECURE=false
alembic upgrade head
uvicorn app.main:app --reload          # API docs: http://localhost:8000/api/docs

# Frontend
cd frontend
npm install
npm run dev                             # proxies /api to localhost:8000
```

A throwaway database for development:

```bash
docker run -d --name budgie-dev-db -p 5432:5432 \
  -e POSTGRES_USER=budgie -e POSTGRES_PASSWORD=budgie -e POSTGRES_DB=budgie postgres:16-alpine
```

**Schema changes:** update the models in `backend/app/models.py`, then create a migration with `alembic revision --autogenerate -m "<description>"`.

### Website and guides

The website is built from the Markdown in `docs/`: `docs/admin` and `docs/user` in English, the same files under `docs/de` in German. A change to a guide goes into both languages. The GitHub wiki is generated from `docs/` too and overwritten on every sync, so do not edit it by hand. Node.js 22 is enough:

```bash
cd website
npm ci
npm run dev
npm run build                           # also checks links, anchors and images
cd ..
node scripts/wiki-sync/build.mjs /tmp/wiki      # from the repository root
```

## Guidelines

### Code

- Keep changes focused. One pull request should address one topic.
- **Database schema changes** always go through a new Alembic revision (`alembic revision --autogenerate -m "<description>"`). Never edit a migration that has already been released.
- **Categorization invariants:** manual assignments are never overwritten automatically, and rules take precedence over AI assignments. Please keep it that way and cover changes with tests.
- **Credentials:** the online banking PIN is not persisted unless the user opts in to automatic sync for a connection. It is then stored only encrypted via `app/crypto.py` and deleted again when automatic sync is turned off, the login or customer ID changes, or the bank rejects it. It must never be logged. Other bank data stored in the database must be encrypted via `app/crypto.py`.
- **UI:** the app uses its own form components in `frontend/src/lib/ui` instead of native selects, date pickers etc. Please reuse them. The UI is available in German and English: every text goes into both `frontend/src/lib/i18n/de.ts` and `frontend/src/lib/i18n/en.ts`.
- Code, comments, commit messages and documentation are written in **English**. The guides also exist in German under `docs/de`.

### Tests

Run the checks that CI runs before opening a pull request:

```bash
# Backend (pip install --require-hashes -r requirements-dev.txt)
cd backend
ruff check .
ruff format --check .
mypy
pytest --cov --cov-report=term

# Frontend (npm ci)
cd frontend
npm run lint
npm run check
npm run test:coverage
npm run build
```

Use `ruff format .` and `npm run format` to fix formatting issues.

#### Property-based tests

Pure helpers in `frontend/src/lib` (formatting, parsing, progress and summary calculations) are additionally covered by property-based tests written with [fast-check](https://fast-check.dev). They live next to the module in `<module>.property.test.ts` and assert invariants (never throwing, value bounds, round-trips, idempotence) over many generated inputs instead of fixed examples. If a property fails, fast-check prints a minimal counterexample and a seed to reproduce it. Please add such tests when you add or change a pure helper.

### Pre-commit hooks

[pre-commit](https://pre-commit.com) runs fast checks (whitespace, YAML/TOML syntax, private keys, secrets via gitleaks, ruff, prettier and eslint) before every commit:

```bash
pip install pre-commit && pre-commit install
pre-commit run --all-files   # optional: check the whole repository once
```

The frontend hooks need `npm ci` in `frontend/` first.

New features and bug fixes should come with tests. FinTS code is tested against a fake bank client (`backend/tests/test_fints.py`); tests must never talk to a real bank.

### Adding a brand logo

Logos in front of transactions are bundled from three sources. Use the first one that has the company:

1. [Simple Icons](https://simpleicons.org) (CC0), filled brand logos.
2. [Font Awesome Free](https://fontawesome.com) (CC BY 4.0), for a few brands missing there.
3. [Arcticons](https://arcticons.com) (CC BY-SA 4.0), line icons drawn after app icons.

To add one:

1. Add the brand id and its Simple Icons slug, Font Awesome export or Arcticons name to `frontend/scripts/build-brand-icons.mjs`. Check that it is the company meant, not another one with the same name: the `source` of a Simple Icons entry, and for all sources how the icon looks (for example, the `kik` icons are the messenger, not the discounter). A Simple Icons entry with its own licence is rejected unless that licence is allowed in the script.
2. Regenerate the committed `icons.ts` and `arcticons.ts` in `frontend/src/lib/brands/`, using the command in the header of the script. Do not add the icon packages to `package.json`.
3. Add a rule to `frontend/src/lib/brands/match.ts`. Use `phrases` only for distinctive names; names that are also ordinary words, first names or surnames go into `strict`.
4. Add examples with made-up data to `match.test.ts`, including names that must not match.
5. If you add Font Awesome icons, list them in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

### Adding a merchant kind

1. Add the parser in `backend/app/merchants/` and an entry in `KINDS` in `backend/app/merchants/kinds.py`.
2. Add the kind to the `Literal` of `MerchantAccountIn` in `backend/app/schemas.py` and a `merchants.unknown_format.<kind>` message in `backend/app/i18n.py`.
3. In the frontend, add it to `MerchantKind` in `lib/types.ts`, to `lib/merchants/kinds.ts` and to the icons in `MerchantSection.svelte`.
4. Add its texts to `de.ts` and `en.ts`: the `<kind>` block of the upload dialog, `accountsPage.shops.count.<kind>`, `merchants.add.<kind>`, `review.<kind>` and `review.page.<kind>` (with `<kind>Intro`); `npm run check` reports missing ones.

### Commits and pull requests

- Write commit messages in the [Conventional Commits](https://www.conventionalcommits.org) format (`feat:`, `fix:`, `chore:`, `refactor:`, `docs:`, …, with an optional scope) and in the imperative mood ("feat(import): add CSV import for …", not "Added …"), with a short summary line and an optional body explaining *why*.
- Fill in the pull request template, link related issues and add screenshots for UI changes (with fake data).
- CI must be green before a pull request is merged.

## Releasing

Releases follow [Semantic Versioning](https://semver.org) and are cut from `main`:

1. Move the entries under `## [Unreleased]` in `CHANGELOG.md` to a new `## [X.Y.Z] - YYYY-MM-DD` section and update the compare links at the bottom.
2. Set the same version in `backend/app/main.py` and `frontend/package.json` (and `frontend/package-lock.json`).
3. Merge these changes, then push a tag `vX.Y.Z` on that commit (or create it from the GitHub *Releases* page).

The CI workflow then builds and publishes the images `X.Y.Z`, `X.Y` and `latest` to GHCR and creates the GitHub release with the changelog section as release notes. A tag with a suffix such as `v1.0.0-rc.1` becomes a pre-release and does not move `latest`. Pushes to `main` are published as `edge`.

## License

By contributing, you agree that your contributions are licensed under the [MIT License](LICENSE).

## Python dependencies

The backend dependencies are hash-locked. Top-level pins live in `backend/requirements.in` (runtime) and `backend/requirements-dev.in` (development tools, constrained to the runtime lock). Do not edit the generated `requirements.txt` and `requirements-dev.txt` by hand. After changing a `.in` file, regenerate both locks with Python 3.13 on Linux x86_64 (the platform of the image and CI), runtime first:

```bash
cd backend
pip install pip-tools
pip-compile --generate-hashes --allow-unsafe --strip-extras --output-file=requirements.txt requirements.in
pip-compile --generate-hashes --allow-unsafe --strip-extras --output-file=requirements-dev.txt requirements-dev.in
```

Dependabot understands this layout and regenerates the hashes itself.
