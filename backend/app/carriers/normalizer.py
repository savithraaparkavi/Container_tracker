import re
import unicodedata


_SEPARATORS = re.compile(r"[\W_]+", re.UNICODE)


def normalize_company_name(company_name: str) -> str:
    normalized = unicodedata.normalize("NFKC", company_name).casefold()
    normalized = _SEPARATORS.sub(" ", normalized)
    return " ".join(normalized.split())
