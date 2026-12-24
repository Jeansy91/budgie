"""Text handling shared across modules."""

# For `str.translate`: German umlauts spelled out. Lower case only, so lower or casefold the text first.
UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})


def like_pattern(text: str) -> str:
    """LIKE pattern finding the stripped text anywhere. `%`, `_` and backslash in it are taken literally."""
    # Backslash is the default LIKE escape of PostgreSQL, so it has to be escaped first
    escaped = text.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
