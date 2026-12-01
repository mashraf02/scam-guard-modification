"""Detect and mask personal identifiers before public display."""
import re

PATTERNS = {
    # Bangladeshi mobile numbers: 01XXXXXXXXX, +8801XXXXXXXXX, with optional spaces/dashes
    "phone": re.compile(r"(?:\+?88[\s-]?)?0?1[3-9]\d{2}[\s-]?\d{3}[\s-]?\d{3}"),
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    "long_number": re.compile(r"\b\d{10,19}\b"),  # account / card / NID-like numbers
    "nid_bn_digits": re.compile(r"[০-৯]{10,17}"),
}
MASK = "[redacted]"


def detect(text: str) -> list[str]:
    return sorted({name for name, rx in PATTERNS.items() if rx.search(text or "")})


def redact(text: str) -> str:
    out = text or ""
    for rx in PATTERNS.values():
        out = rx.sub(MASK, out)
    return out
