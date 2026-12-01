"""Attribute extraction and grounded text generation without an AI API.

Everything here is derived from the item's own text; nothing is invented.
"""
import re
from html import unescape

PLATFORMS = [
    ("bKash", r"bkash|বিকাশ"), ("Nagad", r"\bnagad\b|নগদ"), ("Rocket", r"\brocket\b|রকেট"),
    ("Facebook", r"facebook|ফেসবুক|\bfb\b|messenger|মেসেঞ্জার"), ("Instagram", r"instagram|ইনস্টাগ্রাম"),
    ("WhatsApp", r"whatsapp|হোয়াটসঅ্যাপ"), ("Telegram", r"telegram|টেলিগ্রাম"), ("IMO", r"\bimo\b|ইমো"),
    ("YouTube", r"youtube|ইউটিউব"), ("TikTok", r"tiktok|টিকটক"), ("Phone call", r"\bcall|ফোন|কল করে"),
    ("SMS", r"\bsms\b|এসএমএস|মেসেজ"), ("Website", r"website|ওয়েবসাইট|link|লিংক"), ("Mobile app", r"\bapps?\b|অ্যাপ"),
    ("Email", r"e-?mail|ইমেইল"), ("In person", r"\bbus\b|বাসে|লঞ্চে|ট্রেনে|রাস্তায়"),
]
AUDIENCES = [
    ("Job seekers", r"job|চাকরি|নিয়োগ|recruit"), ("Students", r"student|শিক্ষার্থী|ছাত্র"),
    ("Migrant workers", r"visa|ভিসা|বিদেশ|migrant|প্রবাসী|malaysia|মালয়েশিয়া|saudi|সৌদি"),
    ("Women", r"\bwomen\b|\bwoman\b|নারী|মহিলা"), ("Older people", r"elderly|retire|বয়স্ক|অবসরপ্রাপ্ত"),
    ("Freelancers", r"freelanc|ফ্রিল্যান্স"), ("Online shoppers", r"order|অর্ডার|shop|শপ|delivery|ডেলিভারি"),
    ("Investors", r"invest|বিনিয়োগ|trading|ট্রেডিং|crypto|ক্রিপ্টো"), ("Mobile wallet users", r"bkash|বিকাশ|nagad|নগদ|rocket|রকেট"),
    ("Travellers", r"passenger|যাত্রী|\bbus\b|বাসে"),
]
METHODS = [
    ("Asks for OTP or PIN", r"otp|ওটিপি|pin|পিন|verification code|কোড"),
    ("Impersonates staff or officials", r"posing|impersonat|পরিচয়ে|সেজে|পরিচয় দিয়ে|customer care|কাস্টমার কেয়ার"),
    ("Fake link or website", r"link|লিংক|website|ওয়েবসাইট|phishing|ফিশিং"),
    ("Advance payment or fee", r"advance|অগ্রিম|fee|ফি|charge|চার্জ"),
    ("Promise of high returns", r"double|দ্বিগুণ|profit|লাভ|return|মুনাফা"),
    ("Threats or blackmail", r"threat|হুমকি|blackmail|ব্ল্যাকমেইল|viral|ভাইরাল"),
    ("Prize or giveaway bait", r"prize|পুরস্কার|lottery|লটারি|giveaway|গিভঅ্যাওয়ে|free|ফ্রি"),
    ("“Sent by mistake” refund trick", r"by mistake|ভুল করে"),
    ("Drugging or physical robbery", r"drug|অজ্ঞান|মলম"),
    ("Account takeover", r"hack|হ্যাক"),
]
BD_TERMS = r"bangladesh|বাংলাদেশ|dhaka|ঢাকা|chattogram|chittagong|চট্টগ্রাম|sylhet|সিলেট|khulna|খুলনা|rajshahi|রাজশাহী|barishal|বরিশাল|rangpur|রংপুর|mymensingh|ময়মনসিংহ|bkash|বিকাশ|nagad|নগদ|\bbd\b|\.bd\b|টাকা|\btk\b|৳"
AMOUNT = re.compile(r"(?:৳|tk\.?|taka|টাকা)\s*([\d০-৯,.]+)|([\d০-৯,.]+)\s*(lakh|লাখ|crore|কোটি|হাজার|thousand|টাকা|taka|tk)", re.I)
BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def _find(pairs, text):
    return [label for label, rx in pairs if re.search(rx, text, re.I)]


def financial_risk(text: str) -> dict:
    best = 0.0
    for m in AMOUNT.finditer(text):
        num = (m.group(1) or m.group(2) or "0").translate(BN_DIGITS).replace(",", "")
        try:
            v = float(num)
        except ValueError:
            continue
        unit = (m.group(3) or "").lower()
        v *= {"lakh": 1e5, "লাখ": 1e5, "crore": 1e7, "কোটি": 1e7, "হাজার": 1e3, "thousand": 1e3}.get(unit, 1)
        best = max(best, v)
    if re.search(r"crore|কোটি", text, re.I) or best >= 1e6:
        level = "high"
    elif best >= 2e4 or re.search(r"lakh|লাখ", text, re.I):
        level = "medium"
    elif best > 0:
        level = "low"
    else:
        level = "unknown"
    return {"level": level, "max_amount_bdt": best or None}


def extract(title: str, text: str, category=None, language="en", keyword_hits=None) -> dict:
    raw = f"{title} {text}"
    methods = _find(METHODS, raw)
    signs = list(dict.fromkeys(methods + ((category.warning_signs or [])[:2] if category else [])))
    country = "Bangladesh" if re.search(BD_TERMS, raw, re.I) or language in ("bn", "bn-Latn") else "Unknown"
    keywords = []
    if category:
        keywords = [k for k in (category.keywords or []) if k and k.lower() in raw.lower()][:6]
    return {
        "platform": _find(PLATFORMS, raw)[:4],
        "target_audience": _find(AUDIENCES, raw)[:3],
        "method": methods[:4],
        "financial_risk": financial_risk(raw),
        "warning_signs": signs[:5],
        "country": country,
        "language": language,
        "keywords": keywords or list((keyword_hits or {}).keys())[:4],
    }


PUBLISHER_SUFFIX = re.compile(r"\s+[-–|:]\s+[^-–|:]{2,60}$")


def clean_title(title: str, source_name: str = "") -> str:
    t = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", title or ""))).strip()
    if source_name and t.lower().endswith(source_name.lower()):
        t = t[: -len(source_name)].rstrip(" -–|:")
    t = PUBLISHER_SUFFIX.sub("", t) if len(t) > 40 else t
    return (t[:137] + "…") if len(t) > 140 else t


SENT = re.compile(r"(?<=[.!?।])\s+")


def extractive_summary(title: str, text: str, max_words=55) -> str:
    """First informative sentences of the source's own description, never new claims."""
    body = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()
    if not body or body.lower().startswith(title.lower()[:40]) and len(body) <= len(title) + 15:
        return ""
    out, words = [], 0
    for s in SENT.split(body):
        w = len(s.split())
        if not s or w < 3:
            continue
        out.append(s)
        words += w
        if words >= max_words * 0.6:
            break
    summary = " ".join(out)
    tokens = summary.split()
    return " ".join(tokens[:max_words]) + ("…" if len(tokens) > max_words else "")
