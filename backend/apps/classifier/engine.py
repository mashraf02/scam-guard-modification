"""Bangla + English scam classifier that runs locally (no API needed).

Two scikit-learn models share character n-gram and word n-gram TF-IDF features:
  * relevance model: is this text about a scam/fraud? (binary, calibrated probabilities)
  * category model:  which scam category? (multinomial logistic regression)
Character n-grams handle Bangla morphology, spelling variants and code-mixed text; word n-grams capture context
("bKash launches feature" vs "posing as bKash agent"), so a brand name alone does not make an item a scam.
Admin-managed keywords add a small, bounded boost. An optional LLM (Anthropic or local Ollama) can refine the result.
"""
import hashlib
import logging
import re
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path

import joblib
from django.conf import settings
from django.utils import timezone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_score
from sklearn.pipeline import FeatureUnion, Pipeline

from .data.seed_corpus import NOT_SCAM, SCAM

log = logging.getLogger("scamguard.classifier")
MODEL_NAME = "scamguard-tfidf-lr"
_lock = threading.Lock()
_cache: dict = {}

BN_CHARS = re.compile(r"[ঀ-৿]")
LATIN = re.compile(r"[A-Za-z]")
BANGLISH = re.compile(r"\b(apni|apnar|taka|tk|bikash|vai|bhai|kore|korte|hobe|ache|nai|amar|tomar|dilam|pathan|bolse)\b", re.I)

# Fraud vocabulary. The TF-IDF model scores general news highly, so publishing needs this explicit scam-intent
# signal on top of the score; it is what keeps politics, sport and entertainment out of the feed.
FRAUD_TERMS_EN = re.compile(
    r"\b(scam|scams|scammer|scammers|scamming|scammed|fraud|frauds|fraudster|fraudsters|fraudulent|phishing|phish|"
    r"swindle|swindler|swindled|ponzi|extortion|extortionist|forgery|forged|forger|counterfeit|hacked|hacking|hacker|hackers|"
    r"cybercrime|cyber-crime|cheated|duped|rip-off|ripoff|blackmail|money laundering|identity theft|embezzle|"
    r"embezzlement|otp fraud|fake note|fake currency|fake certificate|fake document|fake job|fake call|fake website)\b", re.I)
# Strong terms only: ambiguous words (ফাঁদ = trap, সাইবার = cyber, গায়েব = vanished) appear in ordinary
# news, so they cannot on their own make an item publishable.
FRAUD_TERMS_BN = re.compile(
    r"প্রতার|প্রতারণ|প্রতারক|জালিয়াত|জাল টাকা|জাল নোট|জাল সনদ|জাল সার্টিফিকেট|জাল দলিল|ভুয়া|ভুয়ো|"
    r"হ্যাক|আত্মসাৎ|লোপাট|হাতিয়ে|ওটিপি|পিন কোড|ফিশিং|স্ক্যাম|টাকা পাচার|চাঁদাবাজ|ব্ল্যাকমেইল")


def fraud_signal(text: str) -> list[str]:
    """Words in the text that state a scam/fraud, e.g. ['fraud', 'ভুয়া']. Empty list = no explicit signal."""
    raw = text or ""
    hits = {m.group(0).lower() for m in FRAUD_TERMS_EN.finditer(raw)}
    hits.update(m.group(0) for m in FRAUD_TERMS_BN.finditer(raw))
    return sorted(hits)


def detect_language(text: str) -> str:
    bn, en = len(BN_CHARS.findall(text or "")), len(LATIN.findall(text or ""))
    if bn + en == 0:
        return "und"
    share = bn / (bn + en)
    if share >= 0.6:
        return "bn"
    if share <= 0.1:
        return "bn-Latn" if len(BANGLISH.findall(text)) >= 2 else "en"
    return "mixed"


def normalise(text: str) -> str:
    t = (text or "").lower()
    t = re.sub(r"https?://\S+", " URL ", t)
    t = re.sub(r"[০-৯\d][০-৯\d,.]*", " NUM ", t)
    return re.sub(r"\s+", " ", t).strip()


def _features():
    return FeatureUnion([
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=1, sublinear_tf=True, max_features=60000)),
        ("word", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=1, sublinear_tf=True,
                                 token_pattern=r"(?u)[\wঀ-৿]+")),
    ])


def training_data():
    """Seed corpus + admin corrections from the database."""
    pos, neg = [(t, slug) for slug, items in SCAM.items() for t in items], list(NOT_SCAM)
    try:
        from .models import TrainingExample

        for ex in TrainingExample.objects.select_related("category"):
            (pos.append((ex.text, ex.category.slug)) if ex.category_id else neg.append(ex.text))
    except Exception:  # tables not migrated yet
        pass
    return pos, neg


@dataclass
class Bundle:
    relevance: Pipeline
    category: Pipeline
    version: str
    trained_at: str
    metrics: dict = field(default_factory=dict)


def train(save=True) -> Bundle:
    pos, neg = training_data()
    rel_x = [normalise(t) for t, _ in pos] + [normalise(t) for t in neg]
    rel_y = [1] * len(pos) + [0] * len(neg)
    relevance = Pipeline([("f", _features()), ("clf", CalibratedClassifierCV(
        LogisticRegression(C=4.0, class_weight="balanced", max_iter=2000), cv=3, method="sigmoid"))])
    relevance.fit(rel_x, rel_y)
    cat_x, cat_y = [normalise(t) for t, _ in pos], [c for _, c in pos]
    category = Pipeline([("f", _features()), ("clf", LogisticRegression(C=8.0, class_weight="balanced", max_iter=3000))])
    category.fit(cat_x, cat_y)
    metrics = {"examples": len(rel_x), "categories": len(set(cat_y))}
    try:
        metrics["relevance_cv_accuracy"] = round(float(cross_val_score(
            Pipeline([("f", _features()), ("clf", LogisticRegression(C=4.0, class_weight="balanced", max_iter=2000))]),
            rel_x, rel_y, cv=4).mean()), 3)
    except ValueError:
        pass
    digest = hashlib.sha1(("|".join(rel_x) + "|".join(cat_y)).encode()).hexdigest()[:8]
    bundle = Bundle(relevance, category, f"{timezone.now():%Y%m%d}-{digest}", timezone.now().isoformat(), metrics)
    if save:
        path = Path(settings.CLASSIFIER_MODEL_DIR)
        path.mkdir(parents=True, exist_ok=True)
        joblib.dump(bundle, path / "model.joblib")
    _cache["bundle"] = bundle
    log.info("Classifier trained: %s", metrics)
    return bundle


def get_bundle() -> Bundle:
    with _lock:
        if "bundle" in _cache:
            return _cache["bundle"]
        path = Path(settings.CLASSIFIER_MODEL_DIR) / "model.joblib"
        if path.exists():
            try:
                _cache["bundle"] = joblib.load(path)
                return _cache["bundle"]
            except Exception as exc:
                log.warning("Could not load classifier, retraining: %s", exc)
        return train(save=True)


def _keyword_boost(text: str) -> tuple[float, dict]:
    from apps.scams.models import ScamKeyword

    t = text.lower()
    hits: dict[str, float] = {}
    for kw in ScamKeyword.objects.filter(is_active=True).select_related("category").only("term", "weight", "category__slug"):
        if kw.term.lower() in t:
            hits[kw.category.slug] = hits.get(kw.category.slug, 0) + kw.weight
    return min(1.0, sum(hits.values()) / 4), hits


@dataclass
class Result:
    language: str
    relevance: float
    is_scam_related: bool
    category: str | None
    confidence: float
    top: list
    model_name: str
    model_version: str
    keyword_hits: dict


def classify(title: str, text: str = "") -> Result:
    b = get_bundle()
    raw = f"{title}. {text}".strip()
    x = [normalise(raw)]
    p_rel = float(b.relevance.predict_proba(x)[0][1])
    boost, hits = _keyword_boost(raw)
    relevance = round(min(1.0, 0.85 * p_rel + 0.15 * boost) if p_rel >= 0.25 else p_rel, 4)
    probs = b.category.predict_proba(x)[0]
    classes = b.category.classes_
    ranked = sorted(zip(classes, probs), key=lambda z: -z[1])
    # Keyword hits nudge the ranking between close candidates; they never override a clear model decision.
    if hits:
        ranked = sorted(((c, p + 0.05 * min(hits.get(c, 0), 2)) for c, p in ranked), key=lambda z: -z[1])
    top = [{"slug": c, "p": round(float(p), 3)} for c, p in ranked[:3]]
    return Result(
        language=detect_language(raw), relevance=relevance, is_scam_related=relevance >= 0.5,
        category=top[0]["slug"] if relevance >= 0.35 else None, confidence=round(float(ranked[0][1]), 4),
        top=top, model_name=MODEL_NAME, model_version=b.version, keyword_hits=hits,
    )


def as_dict(r: Result) -> dict:
    return asdict(r)
