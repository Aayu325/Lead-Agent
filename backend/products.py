import difflib
import re


def _clean(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def normalize_product(raw, catalog: list[dict]) -> str | None:
    """Customer ka likha product catalog ke naam mein badalta hai. Match na mile toh None."""
    if not raw:
        return None
    lookup = {}
    for item in catalog:
        for alias in [item["name"], *item.get("aliases", [])]:
            lookup[_clean(alias)] = item["name"]

    key = _clean(str(raw))
    if key in lookup:
        return lookup[key]
    close = difflib.get_close_matches(key, list(lookup), n=1, cutoff=0.8)
    return lookup[close[0]] if close else None