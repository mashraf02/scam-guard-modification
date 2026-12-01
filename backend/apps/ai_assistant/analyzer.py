"""AI Scam Analyzer: transparent rule signals, optionally refined by an AI provider. Never a verdict."""
import hashlib
import ipaddress
import re
from urllib.parse import urlparse

from django.utils import timezone

from apps.core.redaction import redact
from apps.intelligence.classify import classify

from .models import AIAnalysis
from .providers import AIUnavailable, get_provider

LIMITATIONS = ("This is an automated risk assessment based on wording and link patterns. It is not proof of fraud, "
               "a legal opinion or an official investigation. Scammers change tactics, so a low score does not mean "
               "a message is safe.")

TEXT_RULES = [
    (r"otp|ওটিপি|পিন|pin\s*(code|number)?|verification code|ভেরিফিকেশন কোড|কোডটি", 35, "high",
     "Asks for an OTP or PIN", "Banks, bKash, Nagad and Facebook never ask you to share these codes."),
    (r"password|পাসওয়ার্ড|log ?in (here|now|to)|লগইন করুন", 25, "high",
     "Asks you to log in or share a password", "Login requests through a link are a common phishing method."),
    (r"ভুল করে|ভুলে .{0,20}টাকা|wrong(ly)? sent|mistakenly sent|sent by mistake", 25, "high",
     "\"Sent by mistake\" refund request", "Check your balance in the official app, not by SMS."),
    (r"লটারি|জিতেছেন|বিজয়ী|পুরস্কার|lottery|you (have )?won|winner|prize|congratulations", 25, "medium",
     "Prize or lottery bait", "You can't win a draw you never entered."),
    (r"(অ্যাকাউন্ট|একাউন্ট|সিম|আইডি).{0,25}(বন্ধ|ব্লক|স্থগিত|লক)|account.{0,20}(blocked|suspended|closed|locked|disabled)",
     20, "medium", "Threatens to block your account", "Pressure is used to stop you from checking."),
    (r"জরুরি|এখনই|তাড়াতাড়ি|২৪ ঘণ্টা|urgent|immediately|right now|within \d+ ?(hours?|minutes?|mins?)", 15, "medium",
     "Creates urgency", "Real organisations give you time to verify."),
    (r"(বিকাশ|নগদ|রকেট|bkash|nagad|rocket|bank|ব্যাংক).{0,20}(এজেন্ট|অফিস|কাস্টমার কেয়ার|হেড অফিস|agent|officer|office|customer care|support)",
     20, "medium", "Claims to be bKash, Nagad or bank staff", "Call the official helpline yourself: bKash 16247, Nagad 16167."),
    (r"অগ্রিম|এডভান্স|advance (payment|fee)|registration fee|processing fee|রেজিস্ট্রেশন ফি|জামানত|security deposit", 25,
     "high", "Asks for an advance fee", "Genuine jobs, visas and loans don't need upfront payment to a person."),
    (r"সেন্ড মানি|send money|ক্যাশ ?আউট|cash ?out|রিচার্জ|recharge|টাকা পাঠা|transfer (the )?money", 15, "medium",
     "Asks you to send money", "Confirm with the person on a number you already know."),
    (r"(ভিডিও|ছবি).{0,20}(ভাইরাল|ফাঁস|ছেড়ে দেব)|private (photos?|videos?)|leak your|expose you|মামলা দেব", 30, "high",
     "Threat or blackmail", "Don't pay. Keep evidence and contact the police (999)."),
    (r"কাউকে বলবেন না|শেয়ার করবেন না|গোপন রাখুন|don'?t tell anyone|keep (this|it) secret", 15, "medium",
     "Asks you to keep it secret", "Secrecy stops you from checking with someone you trust."),
    (r"ক্যাশব্যাক|cashback|বোনাস|bonus|free gift|দ্বিগুণ|double your|guaranteed (profit|return)", 10, "low",
     "Offer that sounds too good", "Unrealistic rewards are a common hook."),
]
TEXT_RULES = [(re.compile(p, re.I), w, sev, label, detail) for p, w, sev, label, detail in TEXT_RULES]

OFFICIAL_DOMAINS = {"bkash.com", "nagad.com.bd", "facebook.com", "fb.com", "instagram.com", "google.com",
                    "gmail.com", "dutchbanglabank.com", "youtube.com", "whatsapp.com", "gov.bd"}
BRANDS = ["bkash", "nagad", "facebook", "instagram", "google", "rocket", "dbbl", "whatsapp", "meta"]
SHORTENERS = {"bit.ly", "tinyurl.com", "cutt.ly", "t.ly", "rb.gy", "is.gd", "shorturl.at", "ow.ly", "s.id", "tiny.cc"}
RISKY_TLDS = {"xyz", "top", "click", "live", "buzz", "icu", "rest", "cyou", "monster", "sbs", "cfd", "lol", "online"}
URL_RX = re.compile(r"(https?://[^\s<>\"]+|www\.[^\s<>\"]+)", re.I)


def _registrable(host: str) -> str:
    parts = host.split(".")
    if len(parts) >= 3 and parts[-2] in {"com", "gov", "org", "net", "edu", "co"} and len(parts[-1]) == 2:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def url_signals(url: str) -> list[dict]:
    raw = url if "://" in url else "http://" + url
    p = urlparse(raw)
    host = (p.hostname or "").lower()
    out = []

    def add(w, sev, label, detail):
        out.append({"weight": w, "severity": sev, "label": label, "detail": detail, "spans": []})

    if not host:
        return [{"weight": 10, "severity": "medium", "label": "Malformed link", "detail": "The address could not be parsed.", "spans": []}]
    reg = _registrable(host)
    official = reg in OFFICIAL_DOMAINS or host.endswith(".gov.bd")
    try:
        ipaddress.ip_address(host)
        add(30, "high", "Link uses a raw IP address", "Legitimate services use named domains.")
    except ValueError:
        pass
    if host.startswith("xn--") or ".xn--" in host:
        add(25, "high", "Internationalised (punycode) domain", "Look-alike characters can imitate real brands.")
    if reg in SHORTENERS:
        add(15, "medium", "Shortened link", "The real destination is hidden.")
    if reg.rsplit(".", 1)[-1] in RISKY_TLDS:
        add(15, "medium", f"Uncommon domain ending (.{reg.rsplit('.', 1)[-1]})", "Often used for throwaway scam sites.")
    if not official:
        for b in BRANDS:
            if b in host.replace("-", ""):
                add(35, "high", f"Mentions “{b}” but isn't an official {b} domain",
                    f"The registered domain is {reg}. Check the exact address.")
                break
    if "@" in (p.netloc or ""):
        add(25, "high", "Link hides its real destination with “@”", "Everything before @ is ignored by the browser.")
    if host.count(".") >= 4:
        add(10, "low", "Many subdomains", "Long chains of subdomains can disguise the real site.")
    if p.scheme == "http":
        add(5, "low", "Not using HTTPS", "Never enter details on an unencrypted page.")
    if official and not out:
        add(0, "info", f"Registered domain is {reg}",
            "This matches an official domain. A real domain can still host a scam message, so stay careful.")
    return out


def _level(score: int) -> str:
    return "high" if score >= 50 else "medium" if score >= 20 else "low"


def analyze(text: str, input_type: str = "text", user=None) -> dict:
    text = (text or "").strip()
    signals, score = [], 0
    for rx, w, sev, label, detail in TEXT_RULES:
        spans = [[m.start(), m.end()] for m in rx.finditer(text)]
        if spans:
            signals.append({"weight": w, "severity": sev, "label": label, "detail": detail, "spans": spans})
    urls = [text] if input_type == "url" else URL_RX.findall(text)
    for u in urls[:5]:
        for sig in url_signals(u.strip(".,)")):
            start = text.find(u)
            sig["spans"] = [[start, start + len(u)]] if start >= 0 else []
            signals.append(sig)
    if input_type == "email":
        m = re.search(r"from:\s*.*?@([\w.-]+)", text, re.I)
        if m:
            dom = m.group(1).lower()
            if any(b in dom for b in BRANDS) and _registrable(dom) not in OFFICIAL_DOMAINS:
                signals.append({"weight": 30, "severity": "high", "label": "Sender domain imitates a brand",
                                "detail": f"Sent from {dom}.", "spans": []})
    score = min(100, sum(s["weight"] for s in signals))
    cat = classify(text)
    actions = [
        "Don't reply, click links, or share any code, PIN or password.",
        "Contact the organisation through its official app, website or helpline, not the contact in the message.",
    ]
    if score >= 50:
        actions.append("If you already shared a code or sent money, call your provider's helpline now (bKash 16247, Nagad 16167).")
        actions.append("Keep screenshots and report it on ScamGuard to warn others.")
    result = {
        "risk_level": _level(score), "score": score,
        "signals": sorted(signals, key=lambda s: -s["weight"]),
        "potential_category": {"slug": cat.slug, "name": cat.name} if cat else None,
        "explanation": (f"We found {len(signals)} warning sign{'s' if len(signals) != 1 else ''} commonly seen in scams."
                        if signals else "We didn't find common warning signs in this text."),
        "recommended_actions": actions,
        "limitations": LIMITATIONS,
        "ai_generated": False, "provider": "rules", "model": "",
        "analyzed_at": timezone.now().isoformat(),
    }

    provider = get_provider()
    if provider.available:
        try:
            data = provider.complete_json(
                "You assess messages that people in Bangladesh suspect are scams. Be calibrated: never state that a "
                "message is certainly fraud. Use only the message and the rule signals given. Write plain English.",
                f"Input type: {input_type}\nRule signals: {[s['label'] for s in signals]}\n"
                f"Message (personal identifiers removed):\n\"\"\"{redact(text)[:3500]}\"\"\"\n\n"
                'Return {"risk_level": "low|medium|high", "explanation": "2-3 sentences", '
                '"additional_signals": ["..."], "recommended_actions": ["..."]}',
            )
            if data.get("risk_level") in ("low", "medium", "high"):
                order = ["low", "medium", "high"]
                # AI may raise the level, but never lowers a strong rule finding.
                result["risk_level"] = max(result["risk_level"], data["risk_level"], key=order.index)
            if isinstance(data.get("explanation"), str):
                result["explanation"] = data["explanation"][:800]
            for extra in (data.get("additional_signals") or [])[:4]:
                result["signals"].append({"weight": 0, "severity": "ai", "label": str(extra)[:140],
                                          "detail": "Identified by the AI model.", "spans": []})
            if data.get("recommended_actions"):
                result["recommended_actions"] = [str(a)[:200] for a in data["recommended_actions"][:5]] + actions[:1]
            result.update(ai_generated=True, provider=provider.name, model=provider.model)
        except AIUnavailable as exc:
            result["ai_note"] = f"AI review unavailable ({exc}). Showing rule-based signals only."

    AIAnalysis.objects.create(
        user=user if getattr(user, "is_authenticated", False) else None, input_type=input_type,
        input_excerpt=redact(text)[:500], input_hash=hashlib.sha256(text.encode()).hexdigest(),
        result={k: result[k] for k in ("risk_level", "score", "potential_category")},
        risk_level=result["risk_level"], provider=result["provider"], model=result["model"],
    )
    return result
