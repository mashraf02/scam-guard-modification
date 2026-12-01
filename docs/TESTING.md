# Testing

```bash
cd backend && python manage.py test tests          # 77 tests, ~25 s, no network needed
cd frontend && npm run typecheck && npm run build
```

Network calls in tests are replaced with fixtures in `backend/tests/fixtures/` (Google News RSS, YouTube Atom,
GDELT JSON, Reddit Atom, OpenPhish text, a CIRT listing page). Fixture items use `.test` domains and are never
loaded into a real database.

## What is covered

| Area | Tests |
|---|---|
| Classifier | bn / en / Banglish detection; contextual decisions (a scam about bKash is relevant, "bKash launches a feature" and cricket are not); category for Bangla job-fraud headline |
| Extraction | platform, method, Bangladesh detection, Bangla-numeral amounts in কোটি/লাখ, empty summary when the source has no text |
| Google News | publisher kept as attribution, irrelevant item dropped, fingerprint duplicate recorded, rule A label, re-run creates nothing |
| YouTube | playable video saved with thumbnail and extractive summary; unrelated video dropped |
| GDELT, CIRT listing, Reddit | relevance filtering, official source publishing, rule B label for community sources |
| OpenPhish | only Bangladesh-related URLs kept, provenance recorded |
| Reliability | pending/unavailable connectors make **no** network calls and create no data; 3 failures → error + admin alert; recovery resets; 429 honours Retry-After; scheduler dispatches only due, enabled connectors |
| Credentials | encrypted at rest, env var wins, API never returns values, unknown names rejected |
| Feed API | only published items, sections, homepage blocks, stats, defanged URLs, URL checker verdicts |
| Moderation | moderators only; verify needs evidence (rule D); recategorize / not-a-scam create training examples; edit summary; mark duplicate; audit trail |
| Admin | connector CRUD, secrets rejected in config, minimum interval, manual run, logs, policy, health, keywords |
| Demo data | every demo item is `is_demo`, `[DEMO]`-prefixed and removable |
| Compliance (v5) | Facebook/Instagram/TikTok pages are never fetched; robots.txt `Disallow` and a 403 robots.txt block requests; only meta tags are kept, never article bodies |
| Publisher sites (v5) | RSS autodiscovery from `<link rel="alternate">`, discovery cached, irrelevant articles never fetched, `og:description` enrichment, news sitemap from robots.txt, robots-disallowed site → Pending configuration with no further requests |
| Threat lists (v5) | Phishing.Database Bangladesh filter, ThreatFox pending without key and authenticated with one |
| Newsletters (v5) | IMAP ingestion, sender allowlist, spoofed (DMARC-fail) mail ignored, unsubscribe links dropped, last UID remembered |
| Link submissions (v5) | YouTube/TikTok oEmbed, nothing public before review, moderator-only queue, approval → community label + redaction + rule C, duplicates counted, honeypot, Facebook never fetched without a token, robots-blocked websites |
| Automation (v5) | Stale "running" tasks closed; Beat schedule contains every collection job |
| v3 (unchanged) | auth, privacy, uploads, moderation, statistics, theme, AI fallback, permissions |

## Checking the collector by hand

```bash
python manage.py seed_sources
python manage.py shell -c "
from apps.collector import pipeline; from apps.sources.models import SourceConnector as S
t = pipeline.run_connector(S.objects.get(name='Prothom Alo · Google News').pk, 'manual'); print(t.status, t.fetched, t.created, t.published, t.message)"
```

Then open Control Room → **Collection logs** (per-run counts) and **AI review** (held items). In production,
`docker compose up` starts Celery worker and beat, and everything runs on schedule.
