"""WCAG contrast checks so admins cannot publish an unreadable theme."""
import re

from .models import CHOICE_TOKENS, COLOR_TOKENS, DEFAULT_TOKENS

HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _lum(hex_color: str) -> float:
    def ch(v):
        v = v / 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    n = int(hex_color[1:], 16)
    r, g, b = (n >> 16) & 255, (n >> 8) & 255, n & 255
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def ratio(a: str, b: str) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return round((la + 0.05) / (lb + 0.05), 2)


def on_color(bg: str) -> str:
    return "#0B1120" if ratio(bg, "#0B1120") >= ratio(bg, "#FFFFFF") else "#FFFFFF"


# (foreground, background, minimum, blocking)
CHECKS = [
    ("text", "background", 4.5, True),
    ("text", "surface", 4.5, True),
    ("text", "surface_2", 4.5, True),
    ("text_muted", "surface", 3.0, True),
    ("text_muted", "background", 3.0, True),
    ("primary", "background", 3.0, False),
    ("danger", "surface", 3.0, False),
    ("warning", "surface", 3.0, False),
]


def validate_tokens(tokens: dict) -> dict:
    errors, warnings, checks = {}, [], []
    clean = {}
    for k, v in tokens.items():
        if k in COLOR_TOKENS:
            if not isinstance(v, str) or not HEX.match(v):
                errors[k] = "Use a 6-digit hex color like #B8FF65."
            else:
                clean[k] = v.upper()
        elif k in CHOICE_TOKENS:
            if v not in CHOICE_TOKENS[k]:
                errors[k] = f"Choose one of: {', '.join(CHOICE_TOKENS[k])}."
            else:
                clean[k] = v
        else:
            errors[k] = "Unsupported theme token."
    merged = {**DEFAULT_TOKENS, **clean}
    if not errors:
        for fg, bg, minimum, blocking in CHECKS:
            r = ratio(merged[fg], merged[bg])
            ok = r >= minimum
            checks.append({"pair": f"{fg} on {bg}", "ratio": r, "minimum": minimum, "ok": ok})
            if not ok:
                msg = f"{fg} on {bg} has contrast {r}:1 (needs {minimum}:1)."
                (errors.setdefault("contrast", []).append(msg) if blocking else warnings.append(msg))
        p = merged["primary"]
        checks.append({"pair": "text on primary buttons", "ratio": ratio(p, on_color(p)), "minimum": 4.5,
                       "ok": ratio(p, on_color(p)) >= 4.5})
    return {"valid": not errors, "errors": errors, "warnings": warnings, "checks": checks, "tokens": clean}
