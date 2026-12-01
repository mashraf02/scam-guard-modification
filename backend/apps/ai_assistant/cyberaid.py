"""CyberAid: answers grounded in ScamGuard's approved knowledge. Says so when it doesn't know."""
import re

from apps.awareness.models import AwarenessArticle
from apps.core.models import ReviewStatus
from apps.intelligence.models import ScamCategory, ScamIntelligence
from apps.recovery.models import RecoveryGuide

from .models import KnowledgeSource
from .providers import AIUnavailable, get_provider

SYSTEM = (
    "You are CyberAid, the assistant of ScamGuard, a Bangladesh scam-awareness platform. "
    "Answer ONLY using the numbered sources provided. Cite them like [1]. If the sources don't cover the question, "
    "say you don't know and point to official help (999 for emergencies, the provider's official helpline). "
    "You are not a bank, the police or a lawyer, and you can't recover accounts or money. Never ask for passwords, "
    "OTPs, PINs or recovery codes. Keep answers short, practical and in plain English (reply in Bangla if the user "
    "writes in Bangla)."
)
URGENT = re.compile(r"threat|blackmail|kill|hurt|kidnap|হুমকি|ব্ল্যাকমেইল|মেরে ফেল", re.I)


def _tokens(text):
    return {w for w in re.findall(r"\w+", (text or "").lower()) if len(w) > 2}


def knowledge():
    docs = []
    for a in AwarenessArticle.objects.filter(is_published=True):
        docs.append({"title": a.title, "url": f"/awareness/{a.slug}", "text": f"{a.summary}\n{a.body[:2500]}"})
    for g in RecoveryGuide.objects.filter(is_published=True).prefetch_related("steps"):
        steps = "\n".join(f"- {s.text}" + (f" ({s.link})" if s.link else "") for s in g.steps.all())
        docs.append({"title": g.title, "url": f"/recovery/{g.slug}",
                     "text": f"{g.summary}\nOfficial recovery: {g.official_url}\n{steps}"})
    for c in ScamCategory.objects.filter(is_active=True):
        docs.append({"title": c.name, "url": f"/scams/{c.slug}", "text": "\n".join(
            [c.short, c.description, "How it works: " + "; ".join(c.tactics),
             "Warning signs: " + "; ".join(c.warning_signs), "Prevention: " + "; ".join(c.prevention),
             " ".join(c.keywords)])})
    for i in ScamIntelligence.objects.filter(review_status=ReviewStatus.APPROVED)[:100]:
        docs.append({"title": i.title, "url": f"/intelligence/{i.pk}", "text": i.summary + "\n" + i.explanation})
    for k in KnowledgeSource.objects.filter(is_approved=True):
        docs.append({"title": k.title, "url": k.url, "text": k.body[:3000]})
    return docs


def retrieve(question, k=5):
    q = _tokens(question)
    scored = []
    for d in knowledge():
        dt = _tokens(d["title"] + " " + d["text"])
        title_hits = len(q & _tokens(d["title"]))
        score = len(q & dt) + 2 * title_hits
        if score:
            scored.append((score, d))
    return [d for _, d in sorted(scored, key=lambda x: -x[0])[:k]]


def answer(question: str, history=None) -> dict:
    sources = retrieve(question)
    refs = [{"title": d["title"], "url": d["url"]} for d in sources]
    urgent = bool(URGENT.search(question))
    provider = get_provider()
    if provider.available and sources:
        ctx = "\n\n".join(f"[{i + 1}] {d['title']}\n{d['text'][:1800]}" for i, d in enumerate(sources))
        convo = "\n".join(f"{m['role']}: {m['content'][:500]}" for m in (history or [])[-6:])
        try:
            text = provider.complete(SYSTEM, f"Sources:\n{ctx}\n\nConversation so far:\n{convo}\n\nQuestion: {question}",
                                     max_tokens=700)
            return {"answer": text, "sources": refs, "grounded": True, "provider": provider.name, "urgent": urgent}
        except AIUnavailable:
            pass
    if not sources:
        return {"answer": ("I couldn't find this in ScamGuard's guides, so I don't want to guess. For an emergency call "
                           "999. For money sent through bKash or Nagad, call 16247 or 16167 straight away. You can also "
                           "browse the Awareness Library or report what happened."),
                "sources": [], "grounded": False, "provider": "none", "urgent": urgent}
    top = sources[0]
    lines = [l.strip() for l in top["text"].splitlines() if l.strip()][:6]
    text = (f"Here's what ScamGuard's guide “{top['title']}” says:\n" + "\n".join(lines) +
            "\n\nOpen the linked guides below for full steps.")
    if not provider.available:
        text += "\n\n(AI answers aren't switched on, so this is taken straight from our guides.)"
    return {"answer": text, "sources": refs, "grounded": True, "provider": "retrieval", "urgent": urgent}
