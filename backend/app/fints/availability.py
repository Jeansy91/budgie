"""Whether FinTS can be used with the current configuration."""

from ..config import get_settings


def missing_settings() -> list[str]:
    settings = get_settings()
    missing = []
    if not settings.fints_product_id:
        missing.append("BUDGIE_FINTS_PRODUCT_ID")
    if len(settings.secret_key) < 16:
        missing.append("BUDGIE_SECRET_KEY")
    return missing
