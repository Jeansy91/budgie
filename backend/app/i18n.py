"""Translations for messages the API shows to users (German and English).

The UI sends its language in the Accept-Language header. `LocaleMiddleware`
stores it for the duration of the request, and `t()` looks up messages in
that language. Code running outside a request (e.g. the FinTS sync thread)
sets the language explicitly with `use_locale()`.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from fastapi import HTTPException
from starlette.types import ASGIApp, Receive, Scope, Send

from .seed import DEFAULT_NAMES

LOCALES = ("de", "en")
DEFAULT_LOCALE = "de"

_locale: ContextVar[str] = ContextVar("locale", default=DEFAULT_LOCALE)

MESSAGES: dict[str, dict[str, str]] = {
    # Authentication and users
    "auth.not_signed_in": {"de": "Nicht angemeldet", "en": "Not signed in"},
    "auth.session_expired": {"de": "Sitzung abgelaufen", "en": "Session expired"},
    "auth.admin_only": {"de": "Nur für Administratoren", "en": "Administrators only"},
    "auth.already_set_up": {"de": "Budgie ist bereits eingerichtet", "en": "Budgie is already set up"},
    "auth.invalid_login": {"de": "Nutzername oder Passwort falsch", "en": "Wrong username or password"},
    "auth.wrong_password": {"de": "Aktuelles Passwort falsch", "en": "Current password is wrong"},
    "auth.wrong_code": {"de": "Falscher Code", "en": "Wrong code"},
    "auth.login_expired": {
        "de": "Anmeldung abgelaufen. Bitte gib dein Passwort erneut ein",
        "en": "Sign-in expired. Please enter your password again",
    },
    "auth.second_factor_locked": {
        "de": "Zu viele falsche Codes. Versuche es in 15 Minuten erneut",
        "en": "Too many wrong codes. Try again in 15 minutes",
    },
    "auth.totp_unavailable": {
        "de": "Zwei-Faktor-Anmeldung braucht BUDGIE_SECRET_KEY (mindestens 16 Zeichen)",
        "en": "Two-factor authentication needs BUDGIE_SECRET_KEY (at least 16 characters)",
    },
    "auth.totp_already_enabled": {
        "de": "Zwei-Faktor-Anmeldung ist bereits aktiv",
        "en": "Two-factor authentication is already on",
    },
    "auth.totp_not_enabled": {"de": "Zwei-Faktor-Anmeldung ist nicht aktiv", "en": "Two-factor authentication is off"},
    "auth.totp_not_set_up": {"de": "Bitte starte die Einrichtung erneut", "en": "Please start the setup again"},
    "auth.passkey_failed": {"de": "Anmeldung mit Passkey fehlgeschlagen", "en": "Signing in with the passkey failed"},
    "auth.passkey_register_failed": {
        "de": "Der Passkey konnte nicht hinzugefügt werden",
        "en": "The passkey could not be added",
    },
    "auth.passkey_exists": {"de": "Dieser Passkey ist bereits registriert", "en": "This passkey is already registered"},
    "auth.passkey_not_found": {"de": "Passkey nicht gefunden", "en": "Passkey not found"},
    "auth.passkey_origin": {
        "de": "Passkeys sind unter dieser Adresse nicht verfügbar",
        "en": "Passkeys are not available at this address",
    },
    "users.username_taken": {"de": "Nutzername ist vergeben", "en": "Username is already taken"},
    "users.not_found": {"de": "Nutzer nicht gefunden", "en": "User not found"},
    "users.cannot_delete_self": {"de": "Du kannst dich nicht selbst löschen", "en": "You cannot delete yourself"},
    "users.cannot_reset_self": {
        "de": "Deinen eigenen Anmeldeschutz änderst du in den Einstellungen",
        "en": "Change your own sign-in protection in the settings",
    },
    # Accounts
    "accounts.not_found": {"de": "Konto nicht gefunden", "en": "Account not found"},
    "accounts.unknown_user": {"de": "Unbekannter Nutzer", "en": "Unknown user"},
    "accounts.iban_exists": {
        "de": "Ein Konto mit dieser IBAN gibt es schon",
        "en": "An account with this IBAN already exists",
    },
    "accounts.cash_name": {"de": "Bargeld", "en": "Cash"},
    # Categories
    "categories.not_found": {"de": "Kategorie nicht gefunden", "en": "Category not found"},
    "categories.two_levels": {
        "de": "Nur zwei Ebenen: Haupt- und Unterkategorie",
        "en": "Only two levels: main category and subcategory",
    },
    "categories.exists": {"de": "Diese Kategorie gibt es schon", "en": "This category already exists"},
    "categories.kind_on_main": {
        "de": "Die Art wird an der Hauptkategorie festgelegt",
        "en": "The kind is set on the main category",
    },
    "categories.move_main": {
        "de": "Hauptkategorien lassen sich nicht verschieben",
        "en": "Main categories cannot be moved",
    },
    "categories.move_conflict": {
        "de": "„{main}“ hat bereits eine Unterkategorie mit diesem Namen. Lege die beiden stattdessen zusammen.",
        "en": "“{main}” already has a subcategory with this name. Merge the two instead.",
    },
    "categories.merge_self": {
        "de": "Eine Kategorie lässt sich nicht mit sich selbst zusammenlegen",
        "en": "A category cannot be merged with itself",
    },
    "categories.merge_levels": {
        "de": "Zusammenlegen geht nur auf derselben Ebene: Haupt- oder Unterkategorien",
        "en": "Only categories on the same level can be merged: two main categories or two subcategories",
    },
    "reports.no_transfers": {
        "de": "Für Umbuchungskategorien gibt es keine Auswertung",
        "en": "There is no report for transfer categories",
    },
    "reports.bad_year": {
        "de": "Ungültiges Jahr",
        "en": "Invalid year",
    },
    "budgets.expense_only": {
        "de": "Ein Budget gibt es nur für Ausgabenkategorien",
        "en": "Only expense categories can have a budget",
    },
    "categories.unknown": {"de": "Unbekannte Kategorie", "en": "Unknown category"},
    "categories.none": {"de": "Ohne Kategorie", "en": "Uncategorized"},
    # Split transactions and receipts
    "splits.too_few": {
        "de": "Eine Aufteilung braucht mindestens zwei Teile",
        "en": "A split needs at least two shares",
    },
    "splits.too_many": {"de": "Höchstens {max} Teile", "en": "At most {max} shares"},
    "splits.no_category": {"de": "Jeder Teil braucht eine Kategorie", "en": "Every share needs a category"},
    "splits.bad_amount": {
        "de": "Beträge brauchen höchstens zwei Nachkommastellen und dürfen nicht 0 sein",
        "en": "Amounts need at most two decimal places and must not be 0",
    },
    "splits.sum_mismatch": {
        "de": "Die Summe der Teile muss genau dem Buchungsbetrag entsprechen",
        "en": "The shares must add up to exactly the transaction amount",
    },
    "splits.amount_locked": {
        "de": "Der Betrag einer aufgeteilten Buchung lässt sich nicht ändern. Hebe zuerst die Aufteilung auf.",
        "en": "The amount of a split transaction cannot be changed. Remove the split first.",
    },
    "receipts.not_found": {"de": "Beleg nicht gefunden", "en": "Receipt not found"},
    "receipts.too_large": {
        "de": "Die Datei ist zu groß (höchstens {limit})",
        "en": "The file is too large (at most {limit})",
    },
    "receipts.unsupported_type": {
        "de": "Nur PDF, JPEG, PNG und WebP werden unterstützt",
        "en": "Only PDF, JPEG, PNG and WebP are supported",
    },
    "receipts.too_many": {
        "de": "Höchstens {max} Belege pro Buchung",
        "en": "At most {max} receipts per transaction",
    },
    "receipts.cannot_read": {
        "de": "Dieser Beleg kann nicht (noch einmal) ausgelesen werden",
        "en": "This receipt cannot be read (again)",
    },
    "receipts.read_failed": {
        "de": "Der Beleg konnte gerade nicht gelesen werden. Versuche es später noch einmal.",
        "en": "The receipt could not be read right now. Try again later.",
    },
    "receipts.no_items": {"de": "Der Beleg hat keine Positionen", "en": "The receipt has no items"},
    "receipts.too_many_items": {"de": "Höchstens {max} Positionen", "en": "At most {max} items"},
    "receipts.no_category": {"de": "Jede Position braucht eine Kategorie", "en": "Every item needs a category"},
    "receipts.bad_item": {
        "de": "Ungültige Position: Name, Menge oder Betrag prüfen",
        "en": "Invalid item: check name, quantity and amount",
    },
    "receipts.sum_mismatch": {
        "de": "Die Summe der Positionen muss genau dem Buchungsbetrag entsprechen",
        "en": "The items must add up to exactly the transaction amount",
    },
    # Rules and transactions
    "rules.not_found": {"de": "Regel nicht gefunden", "en": "Rule not found"},
    "rules.invalid_regex": {
        "de": "Ungültiger regulärer Ausdruck: {error}",
        "en": "Invalid regular expression: {error}",
    },
    "transactions.not_found": {"de": "Buchung nicht gefunden", "en": "Transaction not found"},
    "transactions.bad_month": {"de": "Monat im Format JJJJ-MM angeben", "en": "Give the month as YYYY-MM"},
    "transactions.no_payee_for_rule": {
        "de": "Kein Empfänger für die Regel vorhanden",
        "en": "There is no payee to create a rule from",
    },
    "transactions.not_manual": {
        "de": "Nur manuell erfasste Buchungen können geändert oder gelöscht werden",
        "en": "Only manually entered transactions can be changed or deleted",
    },
    "transactions.zero_amount": {"de": "Der Betrag darf nicht null sein", "en": "The amount must not be zero"},
    # Merchant accounts and orders
    "merchants.not_found": {"de": "Händlerkonto nicht gefunden", "en": "Merchant account not found"},
    "merchants.order_not_found": {"de": "Bestellung nicht gefunden", "en": "Order not found"},
    "merchants.link_not_found": {"de": "Verknüpfung nicht gefunden", "en": "Link not found"},
    "merchants.invalid_pattern": {
        "de": "Ungültiger regulärer Ausdruck: {error}",
        "en": "Invalid regular expression: {error}",
    },
    "merchants.unknown_format.amazon": {
        "de": (
            "Diese Datei sieht nicht nach einem Bestellexport aus. "
            "Bitte die ZIP-Datei oder die Bestellhistorie (CSV) hochladen."
        ),
        "en": "This file does not look like an order export. Please upload the ZIP file or the order history (CSV).",
    },
    "merchants.unknown_format.paypal": {
        "de": (
            "Diese Datei sieht nicht nach einem PayPal-Aktivitätsbericht aus. "
            "Bitte die CSV-Datei aus „Aktivitäten“ → „Herunterladen“ (oder eine ZIP mit dieser CSV) hochladen."
        ),
        "en": (
            "This file does not look like a PayPal activity report. "
            "Please upload the CSV from “Activity” → “Download” (or a ZIP containing it)."
        ),
    },
    # Transfers
    "transfers.name_required": {
        "de": "Bitte einen Namen für das Konto angeben",
        "en": "Please give the account a name",
    },
    "transfers.invalid_iban": {"de": "Ungültige IBAN: {iban}", "en": "Invalid IBAN: {iban}"},
    # Own payee logos
    "logos.not_found": {"de": "Logo nicht gefunden", "en": "Logo not found"},
    "logos.invalid_pattern": {
        "de": "Der Name muss 2 bis 200 Buchstaben oder Ziffern enthalten",
        "en": "The name needs 2 to 200 letters or digits",
    },
    "logos.too_large": {"de": "Das Bild ist größer als 300 KB", "en": "The image is larger than 300 KB"},
    "logos.not_png": {
        "de": "Erwartet wird ein PNG mit höchstens 256 × 256 Pixeln",
        "en": "A PNG of at most 256 × 256 pixels is expected",
    },
    "logos.invalid_address": {
        "de": "Ungültige Adresse. Bitte eine Website wie beispiel.de oder eine https-Adresse angeben.",
        "en": "Invalid address. Please enter a website such as example.com or an https address.",
    },
    "logos.no_icon": {
        "de": "Kein Logo gefunden. Du kannst stattdessen ein Bild hochladen.",
        "en": "No logo found. You can upload an image instead.",
    },
    "logos.blocked": {
        "de": "Diese Website erlaubt keinen automatischen Abruf. Du kannst stattdessen ein Bild hochladen.",
        "en": "This website does not allow automatic access. You can upload an image instead.",
    },
    "logos.busy": {
        "de": "Gerade werden schon Logos geholt. Bitte gleich noch einmal versuchen.",
        "en": "Logos are already being fetched. Please try again in a moment.",
    },
    # CSV import
    "import.too_large": {
        "de": "Datei ist zu groß (maximal {limit})",
        "en": "The file is too large (maximum {limit})",
    },
    "import.wrong_account": {
        "de": "Die Datei gehört zu {file_iban}, nicht zu {account_iban}",
        "en": "The file belongs to {file_iban}, not to {account_iban}",
    },
    "import.no_iban": {
        "de": "Keine IBAN in der Datei, bitte Konto auswählen",
        "en": "The file contains no IBAN, please choose an account",
    },
    "csv.invalid_amount": {"de": "Ungültiger Betrag: {value}", "en": "Invalid amount: {value}"},
    "csv.invalid_date": {"de": "Ungültiges Datum: {value}", "en": "Invalid date: {value}"},
    "csv.missing_columns": {"de": "Spalten fehlen: {columns}", "en": "Missing columns: {columns}"},
    "csv.not_ing": {
        "de": "Keine ING-Umsatzanzeige erkannt (Kopfzeile „Buchung;…“ fehlt).",
        "en": "Not an ING transaction export (header line “Buchung;…” is missing).",
    },
    "csv.line": {"de": "Zeile {line}: {error}", "en": "Line {line}: {error}"},
    "csv.invalid_mapping": {"de": "Ungültige Spaltenzuordnung", "en": "Invalid column mapping"},
    "csv.unknown_format": {
        "de": "Dieses CSV-Format kennt Budgie noch nicht. Bitte die Spalten zuordnen.",
        "en": "Budgie does not know this CSV layout yet. Please map the columns.",
    },
    "csv.profile_not_found": {"de": "Vorlage nicht gefunden", "en": "Template not found"},
    "csv.invalid_delimiter": {"de": "Ungültiges Trennzeichen", "en": "Invalid delimiter"},
    "csv.unknown_date_format": {"de": "Unbekanntes Datumsformat", "en": "Unknown date format"},
    "csv.unknown_number_format": {"de": "Unbekanntes Zahlenformat", "en": "Unknown number format"},
    "csv.unknown_fields": {"de": "Unbekannte Felder: {fields}", "en": "Unknown fields: {fields}"},
    "csv.need_date_column": {
        "de": "Bitte die Spalte mit dem Buchungsdatum zuordnen",
        "en": "Please map the column with the booking date",
    },
    "csv.need_amount_column": {
        "de": "Bitte die Spalte mit dem Betrag zuordnen",
        "en": "Please map the column with the amount",
    },
    "csv.wrong_format": {
        "de": "Die Datei sieht nicht wie ein {name}-Export aus",
        "en": "The file does not look like a {name} export",
    },
    "csv.header_outside": {"de": "Die Kopfzeile liegt außerhalb der Datei", "en": "The header row is outside the file"},
    "csv.column_missing": {
        "de": "Eine zugeordnete Spalte gibt es in der Datei nicht",
        "en": "A mapped column does not exist in the file",
    },
    "csv.no_transactions": {"de": "Die Datei enthält keine Buchungen", "en": "The file contains no transactions"},
    # Where to find the CSV export in each bank's online banking (menu names stay German, as in the bank's UI)
    "csv.hint.ing": {
        "de": "Konto öffnen → Umsätze → Zeitraum wählen → als CSV exportieren.",
        "en": "Open the account → “Umsätze” → choose a period → export as CSV.",
    },
    "csv.hint.sparkasse": {
        "de": "Umsätze → Export → „CSV-CAMT-Format“.",
        "en": "“Umsätze” → Export → “CSV-CAMT-Format”.",
    },
    "csv.hint.vr": {"de": "Umsätze → Export → CSV.", "en": "“Umsätze” → Export → CSV."},
    "csv.hint.dkb": {
        "de": "Konto → Umsätze → Download-Symbol → CSV.",
        "en": "Account → “Umsätze” → download icon → CSV.",
    },
    "csv.hint.comdirect": {
        "de": "Umsätze → Zeitraum wählen → Export als CSV. Nur das erste Konto der Datei wird importiert.",
        "en": "“Umsätze” → choose a period → export as CSV. Only the first account in the file is imported.",
    },
    "csv.hint.n26": {"de": "Web-App → Umsätze → Download → CSV.", "en": "Web app → transactions → download → CSV."},
    # AI
    "ai.disabled": {
        "de": "Die KI-Kategorisierung ist ausgeschaltet (BUDGIE_AI_ENABLED)",
        "en": "AI categorization is switched off (BUDGIE_AI_ENABLED)",
    },
    "ai.model_missing": {
        "de": "Modell {model} fehlt, bitte mit „ollama pull {model}“ laden",
        "en": "Model {model} is missing, load it with “ollama pull {model}”",
    },
    "ai.ollama_unreachable": {"de": "Ollama nicht erreichbar: {error}", "en": "Cannot reach Ollama: {error}"},
    # FinTS
    "fints.bank_not_found": {"de": "Bankleitzahl nicht im Verzeichnis", "en": "Bank code not found in the directory"},
    "fints.no_server_url": {
        "de": (
            "Für diese Bankleitzahl ist keine FinTS-Adresse bekannt. Bitte die Adresse angeben "
            "(steht meist in der Hilfe der Bank unter „FinTS“ oder „HBCI PIN/TAN“)."
        ),
        "en": (
            "No FinTS address is known for this bank code. Please enter the address "
            "(usually found in the bank's help pages under “FinTS” or “HBCI PIN/TAN”)."
        ),
    },
    "fints.no_choice_expected": {
        "de": "Der Abruf wartet gerade auf keine Auswahl",
        "en": "The sync is not waiting for a choice",
    },
    "fints.invalid_choice": {"de": "Ungültige Auswahl", "en": "Invalid choice"},
    "fints.choose_mechanism": {"de": "Bitte wähle ein TAN-Verfahren.", "en": "Please choose a TAN method."},
    "fints.choose_medium": {"de": "Bitte wähle das Gerät für die TAN.", "en": "Please choose the device for the TAN."},
    "fints.not_configured": {
        "de": "FinTS ist nicht eingerichtet, es fehlt: {missing}",
        "en": "FinTS is not set up, missing: {missing}",
    },
    "fints.connection_not_found": {"de": "Bankverbindung nicht gefunden", "en": "Bank connection not found"},
    "fints.job_not_found": {"de": "Abruf nicht gefunden", "en": "Sync not found"},
    "fints.no_tan_expected": {"de": "Der Abruf wartet gerade auf keine TAN", "en": "The sync is not waiting for a TAN"},
    "fints.already_running": {
        "de": "Für diese Bankverbindung läuft schon ein Abruf",
        "en": "A sync is already running for this bank connection",
    },
    "fints.product_id_missing": {
        "de": "BUDGIE_FINTS_PRODUCT_ID ist nicht gesetzt",
        "en": "BUDGIE_FINTS_PRODUCT_ID is not set",
    },
    "fints.no_accounts": {"de": "Die Bank hat keine Konten gemeldet", "en": "The bank reported no accounts"},
    "fints.foreign_account": {"de": "Konto gehört einem anderen Nutzer", "en": "Account belongs to another user"},
    "fints.connecting": {"de": "Verbinde mit der Bank …", "en": "Connecting to the bank …"},
    "fints.fetching_accounts": {"de": "Konten werden abgerufen …", "en": "Fetching accounts …"},
    "fints.fetching_transactions": {
        "de": "Umsätze für {account} werden abgerufen …",
        "en": "Fetching transactions for {account} …",
    },
    "fints.approve_in_app": {
        "de": "Bitte den Zugriff in der Banking-App freigeben.",
        "en": "Please approve the access in your banking app.",
    },
    "fints.enter_tan": {"de": "Bitte die TAN eingeben.", "en": "Please enter the TAN."},
    "fints.checking_tan": {"de": "TAN wird geprüft …", "en": "Checking TAN …"},
    "fints.approved": {"de": "Freigabe erhalten …", "en": "Approval received …"},
    "fints.done": {"de": "Abruf abgeschlossen", "en": "Sync complete"},
    "fints.cancelled": {"de": "Abruf abgebrochen", "en": "Sync cancelled"},
    "fints.failed": {"de": "Abruf fehlgeschlagen", "en": "Sync failed"},
    "fints.no_choice": {
        "de": "Keine Auswahl getroffen, der Abruf wurde abgebrochen",
        "en": "No choice was made, the sync was cancelled",
    },
    "fints.no_tan": {
        "de": "Keine TAN eingegangen, der Abruf wurde abgebrochen",
        "en": "No TAN received, the sync was cancelled",
    },
    "fints.no_approval": {
        "de": "Keine Freigabe in der App erhalten, der Abruf wurde abgebrochen",
        "en": "No approval received in the app, the sync was cancelled",
    },
    "fints.pin_rejected": {
        "de": (
            "Die Bank hat die Anmeldung abgelehnt. Bitte Zugangsnummer und PIN prüfen. "
            "Achtung: Nach mehreren falschen PINs sperrt die Bank den Zugang."
        ),
        "en": (
            "The bank rejected the login. Please check the login number and PIN. "
            "Note: the bank locks the access after several wrong PINs."
        ),
    },
    "fints.temporarily_locked": {
        "de": "Der Zugang ist vorübergehend gesperrt. Bitte im Online-Banking entsperren.",
        "en": "The access is temporarily locked. Please unlock it in online banking.",
    },
    "fints.sca_required": {
        "de": "Die Bank verlangt eine starke Kundenauthentifizierung, die nicht abgeschlossen wurde.",
        "en": "The bank requires strong customer authentication, which was not completed.",
    },
    "fints.connection_error": {
        "de": "Keine Verbindung zum FinTS-Server der Bank: {error}",
        "en": "Cannot connect to the bank's FinTS server: {error}",
    },
    "fints.error": {"de": "Fehler beim Abruf: {error}", "en": "Sync error: {error}"},
    "fints.attention.tan_required": {
        "de": (
            "Die Bank verlangt eine TAN oder Freigabe. "
            "Bitte einmal manuell abrufen, dann geht der automatische Abruf weiter."
        ),
        "en": "The bank asked for a TAN or approval. Run a manual fetch once to resume automatic fetching.",
    },
    "fints.attention.manual_sync_required": {
        "de": "Bitte den ersten Abruf manuell starten, danach läuft der automatische Abruf.",
        "en": "Please run the first fetch manually; automatic fetching works after that.",
    },
    "fints.auto_sync_needs_pin": {
        "de": "Für den automatischen Abruf muss die PIN gespeichert werden",
        "en": "Automatic fetching needs the PIN to be stored",
    },
    "fints.import_name": {"de": "FinTS ab {date}", "en": "FinTS from {date}"},
    # Encryption of stored credentials
    "crypto.key_missing": {
        "de": "BUDGIE_SECRET_KEY fehlt oder ist kürzer als 16 Zeichen",
        "en": "BUDGIE_SECRET_KEY is missing or shorter than 16 characters",
    },
    "crypto.cannot_decrypt": {
        "de": "Gespeicherte Bankdaten lassen sich nicht entschlüsseln (BUDGIE_SECRET_KEY geändert?)",
        "en": "Stored bank credentials cannot be decrypted (was BUDGIE_SECRET_KEY changed?)",
    },
}


def get_locale() -> str:
    return _locale.get()


@contextmanager
def use_locale(locale: str) -> Iterator[None]:
    token = _locale.set(locale if locale in LOCALES else DEFAULT_LOCALE)
    try:
        yield
    finally:
        _locale.reset(token)


def t(key: str, **params: object) -> str:
    """Message `key` in the current language, with `{name}` placeholders filled in."""
    entry = MESSAGES[key]
    text = entry.get(get_locale()) or entry[DEFAULT_LOCALE]
    return text.format(**params) if params else text


def http_error(status_code: int, key: str, **params: object) -> HTTPException:
    """HTTPException with a translated detail message."""
    return HTTPException(status_code, t(key, **params))


def date_text(value) -> str:
    """Short numeric date in the current language."""
    return value.strftime("%d.%m.%Y") if get_locale() == "de" else value.isoformat()


def size_text(size: int) -> str:
    """File size with a binary unit, such as "10 MB" or "1,5 GB", in the current language."""
    value, unit = float(size), "B"
    for larger in ("KB", "MB", "GB"):
        if value < 1024:
            break
        value, unit = value / 1024, larger
    number = f"{value:.1f}".removesuffix(".0")
    return f"{number.replace('.', ',') if get_locale() == 'de' else number} {unit}"


def parse_accept_language(header: str | None) -> str:
    """Best supported language from an Accept-Language header, German otherwise."""
    if not header:
        return DEFAULT_LOCALE
    choices: list[tuple[float, int, str]] = []
    for i, part in enumerate(header.split(",")):
        lang, _, params = part.strip().partition(";")
        quality = 1.0
        for param in params.split(";"):
            name, _, value = param.strip().partition("=")
            if name == "q":
                try:
                    quality = float(value)
                except ValueError:
                    quality = 0.0
        base = lang.strip().lower().split("-")[0]
        if base in LOCALES and quality > 0:
            choices.append((-quality, i, base))
    return min(choices)[2] if choices else DEFAULT_LOCALE


class LocaleMiddleware:
    """Sets the request language from the Accept-Language header."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        header = next((v.decode("latin-1") for k, v in scope["headers"] if k == b"accept-language"), None)
        with use_locale(parse_accept_language(header)):
            await self.app(scope, receive, send)


def category_name(category) -> str:
    """Display name of a category: default categories in the request language, own names as entered."""
    if category.default_key:
        names = DEFAULT_NAMES.get(category.default_key)
        if names:
            return names.get(get_locale(), category.name)
    return category.name
