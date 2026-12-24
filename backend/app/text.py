"""Text handling shared across modules."""

# For `str.translate`: German umlauts spelled out. Lower case only, so lower or casefold the text first.
UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})
