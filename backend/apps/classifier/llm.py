"""Optional LLM refinement (Anthropic or local Ollama). The local model's answer is kept if the LLM fails."""
from apps.ai_assistant.providers import AIUnavailable, get_provider

SYSTEM = (
    "You classify short texts about Bangladesh for a scam-awareness site. Use ONLY the given title and text. "
    "Do not add names, numbers or facts. Do not accuse individuals. If the text does not describe a scam, fraud or "
    "a warning about one, set is_scam_related to false."
)


def refine(title: str, text: str, categories: list[str]) -> dict | None:
    p = get_provider()
    if not p.available:
        return None
    try:
        data = p.complete_json(SYSTEM, (
            f"Categories (slugs): {', '.join(categories)}\nTITLE: {title}\nTEXT: {text[:1500]}\n\n"
            'Return {"is_scam_related": bool, "category": "<slug or empty>", "confidence": 0-1, '
            '"summary": "<= 60 words, English, only facts in the text, empty if the text is too thin"}'))
    except AIUnavailable:
        return None
    if data.get("category") not in categories:
        data["category"] = None
    try:
        data["confidence"] = max(0.0, min(1.0, float(data.get("confidence", 0))))
    except (TypeError, ValueError):
        data["confidence"] = 0.0
    data["model"] = f"{p.name}:{p.model}"
    return data
