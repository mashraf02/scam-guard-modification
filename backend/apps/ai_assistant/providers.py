"""AI provider abstraction. Swap providers by implementing AIProvider; nothing else imports an SDK directly."""
import json
import logging
import re

from django.conf import settings

log = logging.getLogger("scamguard.ai")


class AIUnavailable(Exception):
    pass


class AIProvider:
    name = "none"
    model = ""

    @property
    def available(self) -> bool:
        return False

    def complete(self, system: str, prompt: str, max_tokens: int = 600) -> str:
        raise AIUnavailable("No AI provider is configured.")

    def complete_json(self, system: str, prompt: str, max_tokens: int = 800) -> dict:
        text = self.complete(system + "\nRespond with a single JSON object and nothing else.", prompt, max_tokens)
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            raise AIUnavailable("Provider returned no JSON.")
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError as exc:
            raise AIUnavailable(f"Provider returned invalid JSON: {exc}")


class AnthropicProvider(AIProvider):
    name = "anthropic"

    def __init__(self):
        self.model = settings.ANTHROPIC_MODEL

    @property
    def available(self):
        return bool(settings.ANTHROPIC_API_KEY)

    def complete(self, system, prompt, max_tokens=600):
        if not self.available:
            raise AIUnavailable("ANTHROPIC_API_KEY is not set.")
        try:
            import anthropic

            client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY, timeout=30, max_retries=2)
            msg = client.messages.create(model=self.model, max_tokens=max_tokens, system=system,
                                         messages=[{"role": "user", "content": prompt}])
            return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text").strip()
        except Exception as exc:  # network, quota, auth
            log.warning("AI call failed: %s", exc)
            raise AIUnavailable(str(exc)[:200])


class OllamaProvider(AIProvider):
    """Free, local LLM (https://ollama.com). No API key; runs on your own machine or server."""

    name = "ollama"

    def __init__(self):
        self.model = settings.OLLAMA_MODEL
        self._ok = None

    @property
    def available(self):
        if self._ok is None:
            try:
                import requests

                self._ok = requests.get(f"{settings.OLLAMA_URL}/api/tags", timeout=2).ok
            except Exception:
                self._ok = False
        return self._ok

    def complete(self, system, prompt, max_tokens=600):
        import requests

        try:
            r = requests.post(f"{settings.OLLAMA_URL}/api/chat", timeout=120, json={
                "model": self.model, "stream": False, "options": {"num_predict": max_tokens, "temperature": 0.2},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]})
            r.raise_for_status()
            return r.json()["message"]["content"].strip()
        except Exception as exc:
            raise AIUnavailable(f"Ollama error: {exc}"[:200])


def get_provider() -> AIProvider:
    if settings.AI_PROVIDER == "anthropic":
        return AnthropicProvider()
    if settings.AI_PROVIDER == "ollama":
        return OllamaProvider()
    return AIProvider()
