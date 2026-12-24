"""Name normalization for payee logo patterns.

Must behave like `normalize()` in `frontend/src/lib/brands/match.ts`, because the
browser matches the stored patterns against its normalized payee names. Both test
suites run the cases in `backend/tests/data/normalize_cases.json`.
"""

import re
import unicodedata

from ..text import UMLAUTS


def normalize(name: str) -> str:
    """Lower case words separated by single spaces; "&" reads "and" and "+" reads "plus"."""
    text = unicodedata.normalize("NFC", name).lower().translate(UMLAUTS)
    text = "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.category(c).startswith("M"))
    text = text.replace("&", " and ").replace("+", " plus ")
    return re.sub(r"[^a-z0-9]+", " ", text).strip()
