# ScamGuard

**See the scam. Understand the trick. Protect the next person.**

ScamGuard is a Bangladesh-focused scam-intelligence, community-reporting and victim-assistance platform.
It collects scam news from Bangladeshi publishers and public threat feeds, classifies it with a local
Bangla/English/Banglish model, publishes only items that carry an explicit fraud signal, and lets
moderators review everything else before it goes live.

Built with **Django REST Framework** (Python 3.12) and **React + Vite + TypeScript** (Tailwind CSS v4).

> Repository: <https://github.com/mashraf02/scam-guard-modification>

---

## Table of contents

1. [What it does](#what-it-does)
2. [System architecture](#system-architecture)
3. [Data flow: from a feed to the homepage](#data-flow-from-a-feed-to-the-homepage)
4. [Publishing rules and the fraud-signal gate](#publishing-rules-and-the-fraud-signal-gate)
5. [Backend applications](#backend-applications)
6. [Core data model](#core-data-model)
7. [Frontend architecture](#frontend-architecture)
8. [Technology stack](#technology-stack)
9. [Quick start](#quick-start)
10. [Configuration reference](#configuration-reference)
11. [Routes and API](#routes-and-api)
12. [Testing](#testing)
13. [Repository layout](#repository-layout)
14. [Documentation](#documentation)
15. [Known limitations](#known-limitations)

---

## What it does

| Capability | Where |
|---|---|
| Hourly collection from **82 seeded connectors** (newspapers, TV news sites, YouTube, official advisories, GDELT, Reddit, Mastodon, Bluesky, phishing feeds, IMAP newsletters) | `apps/collector`, `apps/sources` |
| Local **32-category** classifier (TF-IDF + calibrated logistic regression) for Bangla, English and Banglish — no API key needed | `apps/classifier` |
| Optional free LLM refinement through **Ollama** (local) or Anthropic (paid) | `apps/ai_assistant` |
| Scam Analyzer, URL reputation check, CyberAid recovery assistant, awareness guides | `/analyzer`, `/check-url`, `/cyberaid`, `/awareness` |
| Scam reporting with private evidence quarantine, PII redaction and tracking codes | `/report`, `/track` |
| Public social/web link submissions | `/submit-link` |
| Control Room: moderation queue, AI review, connectors, automation logs, Theme Studio, audit log | `/control` |
| Live 3D source network (Three.js) | `/sources` |

---

## System architecture

```text
                              ┌─────────────────────────────┐
                              │  Browser (React SPA)        │
                              │  TanStack Query · Zustand   │
                              └──────────────┬──────────────┘
                                             │ JSON over HTTPS, /api/v1
                                             ▼
                    ┌────────────────────────────────────────────┐
                    │ nginx  (or Vite dev server in development) │
                    │ SPA fallback · /api proxy · CSP headers    │
                    └──────────────┬─────────────────────────────┘
                                   ▼
              ┌────────────────────────────────────────────────────┐
              │ Django 5.2 + DRF (gunicorn in prod, runserver dev) │
              │                                                    │
              │  API layer      apps/*/views.py  (DRF viewsets)    │
              │  Domain logic   apps/collector/pipeline.py         │
              │                 apps/classifier/engine.py          │
              │                 apps/moderation, apps/scams        │
              │  Background     Celery worker + beat  (or          │
              │                 `manage.py collect --forever`)     │
              └───────┬───────────────────────┬────────────────────┘
                      │                       │
          ┌───────────▼──────────┐   ┌────────▼──────────────┐
          │ PostgreSQL 16 /      │   │ Storage               │
          │ SQLite (local dev)   │   │ public media/         │
          │                      │   │ private evidence/     │
          └──────────────────────┘   └───────────────────────┘
                      │
          ┌───────────▼──────────┐   ┌───────────────────────┐
          │ Redis 7 (cache,      │   │ Ollama (optional)     │
          │ Celery broker, locks)│   │ 127.0.0.1:11434       │
          └──────────────────────┘   └───────────────────────┘
```

### Runtime processes

| Process | Command | Purpose |
|---|---|---|
| API server | `manage.py runserver` / `gunicorn config.wsgi` | Serves `/api/v1`, `/health/`, `/django-admin/` |
| Frontend dev server | `npm run dev` (Vite) | SPA on `:5173`, proxies `/api` to `:8000` |
| Collector loop | `manage.py collect --forever` | Polls due connectors every 60 s (no Redis/Celery required) |
| Worker + beat (prod) | `celery -A config worker` / `celery -A config beat` | Same collection and automation, scheduled |
| Local LLM | `ollama serve` | Optional; only used when `AI_PROVIDER=ollama` |

Background work never runs inside request handlers in production (the Control Room's **Run now** button is the
single deliberate exception, for diagnosis). In local development `CELERY_TASK_ALWAYS_EAGER=True` runs tasks inline.

### Layers

- **Presentation** — React SPA, route-level code splitting, theme tokens fetched from `/api/v1/site-config/`
  and mapped to CSS variables (`--sg-*`), so a published theme re-skins the site without a rebuild.
- **API** — DRF viewsets with `drf-spectacular` schema generation; stateless JWT auth (access token in memory,
  refresh token in an `httpOnly` cookie scoped to `/api/v1/auth/`).
- **Domain** — classification, publishing decisions, moderation, notifications, analytics. Pure Python, unit-testable.
- **Collection** — one class per connector type implementing `fetch()`, wrapped by a shared pipeline that handles
  deduplication, language detection, classification, and persistence.
- **Persistence** — PostgreSQL in Docker/production, SQLite locally; media split into public and private storage.

---

## Data flow: from a feed to the homepage

```text
1. Connector            SourceConnector (82 rows, one per source) is due
   (RSS / API / HTML)   → connector.fetch() yields RawItem objects
                        → robots.txt and crawl-delay are respected (apps/collector/webpolicy.py)

2. Normalisation        clean_title · canonical URL · content fingerprint
                        → duplicate check against stored posts (exact + 72% title similarity)

3. Classification       apps.classifier.engine
                        → language  (bn | en | bn-Latn | mixed)
                        → relevance (0–1, calibrated logistic regression)
                        → category  (1 of 32 slugs) + extracted attributes (brands, amounts, channels)

4. Fraud-signal gate    engine.fraud_signal(title + description)
                        → explicit scam vocabulary, e.g. প্রতারণা / ভুয়া / ওটিপি / জালিয়াতি / scam / phishing
                        → or an LLM confirmation, when AI_PROVIDER is configured

5. Publishing decision  pipeline.decide()
                        → published (Rule A / Rule B)  or  held (review queue)

6. Persistence          ScamPost + AIClassification (+ PublishedContent when public)

7. Serving              /api/v1/feed/  (published only, newest article first)
                        /api/v1/feed-home/  (homepage blocks, same ordering rule)
```

Steps 1–6 run in the collector process; step 7 is read-only and served from the database.

---

## Publishing rules and the fraud-signal gate

A high relevance score alone is **not** enough: the local model also scores general news highly, so trust tier +
score used to publish politics, sport and entertainment. Every item now needs an explicit fraud signal first.

```python
# apps/collector/pipeline.py (simplified)
if not policy.auto_publish_enabled:                                   → held
if policy.bangladesh_only and country != "Bangladesh":                → held
if not (fraud_signals or llm_confirmed):                              → held   # the gate
if trust_tier in TRUSTED and relevance >= 0.55:                       → published (Rule A, label "source")
if relevance >= 0.75:                                                 → published (Rule B, label "ai_detected")
otherwise                                                             → held
```

| Rule | Trigger | Public label |
|---|---|---|
| **A** | Official or established news/government connector, relevance ≥ `0.55`, fraud signal present | `Reported by source` (links the original article) |
| **B** | Any other connector, relevance ≥ `0.75`, fraud signal present | `AI detected · under review` |
| **C** | Community reports and `/submit-link` submissions | Held until a moderator approves |
| **D** | Moderator attaches evidence and marks **Verify** | `Verified` |
| **Held** | No fraud signal, below threshold, non-Bangladesh, or auto-publish off | Not public — Control Room → AI review |

The fraud lexicon (`apps/classifier/engine.py`) deliberately excludes ambiguous words that appear in ordinary
news (`ফাঁদ` *trap*, `সাইবার` *cyber*, `গায়েব` *vanished*); they cannot publish an item on their own.

Thresholds live in `PublishingPolicy` (defaults `0.35` store / `0.55` trusted / `0.75` AI) and are editable in
Control Room → Publishing policy.

### Re-checking live items

After changing the classifier, the lexicon or the policy, re-apply the rules to what is already public:

```bash
python manage.py retriage --dry-run --show 10   # report only
python manage.py retriage                       # move failing items back to `held`
```

Nothing is deleted: the item keeps its row, leaves the public feed, and appears in the review queue.

---

## Backend applications

| App | Responsibility |
|---|---|
| `core` | Shared UUID/timestamp base model, statuses, upload validation + ClamAV, PII redaction, signed private-file URLs, permissions, JSON logging, health check |
| `accounts` | Custom `User` with roles (`user`, `moderator`, `analyst`, `admin`), JWT auth, email verification, password reset |
| `site_config` | Versioned theme tokens (draft → published → archived, rollback), WCAG contrast checks, homepage sections, site settings |
| `intelligence` | `ScamCategory` taxonomy (32 active), `ScamIntelligence` briefs, `SuspiciousURL`, URL checker |
| `reports` | `ScamReport`, private `Evidence`, incident grouping, status history, similarity suggestions |
| `community` | Posts and stories, quarantined `PostMedia`, comments, reactions, saves |
| `moderation` | Unified queue, actions per content type, flags, takedowns, append-only `AuditLog` |
| `scams` | `ScamPost`, `PublishedContent`, `PublishingPolicy`, `LinkSubmission`, duplicate records, review API, public feed |
| `sources` | `SourcePlatform` (45), `SourceConnector` (82), encrypted `Credential`, social embeds, Facebook Page sharing |
| `collector` | Connector implementations, `webpolicy`, the ingestion pipeline, Celery tasks, `collect` and `retriage` commands |
| `classifier` | Local TF-IDF + logistic-regression model, fraud lexicon, attribute extraction, training command |
| `ai_assistant` | `AIProvider` abstraction (Anthropic / Ollama / none), analyzer, CyberAid, enrichment, optional OCR |
| `news` / `video` | Publisher registries, ingestion runs, articles and video items |
| `integrations` | `AutomationJob` with bounded retry/backoff, quota tracking, social source registry |
| `analytics` | Statistics, trends, k-anonymous geography (`STATS_MIN_GROUP_SIZE`), CSV export |
| `awareness` / `recovery` / `notifications` | Guides, recovery checklists, per-user subscriptions and alerts |

---

## Core data model

```text
User ─┬─< ScamReport ──< Evidence (private storage)
      ├─< Post ──< PostMedia (quarantined) · Comment · Reaction
      └─< Notification

SourcePlatform ──< SourceConnector ──< ScamPost ──< AIClassification
                                            │
                                            ├──< PublishedContent (public)
                                            ├──< DuplicateRecord
                                            └──< AdminReview

ScamCategory ──< ScamPost            PublishingPolicy (singleton)
ScamCategory ──< ScamReport          ThemeConfiguration (versioned)
ScamCategory ──< ScamKeyword         AuditLog (append-only)
```

Key public/private separation: `ScamPost.original_description` and PII stay server-side; the feed serializer
exposes the summary, the source, the original URL and the category only. Evidence and unapproved media are stored
outside the web-served directory and reached through 5-minute signed URLs.

---

## Frontend architecture

```text
src/
├── app/          Router, providers (Query, Auth, ErrorBoundary)
├── pages/        Public pages + control/ (Control Room)
├── features/     Cards, 3D source network, home sections, community widgets
├── components/   Layout (SiteHeader, drawers) and UI primitives
├── services/     TanStack Query hooks (queries.ts) — all API access
├── lib/          Axios client, theme engine, formatting helpers
├── store/        Zustand auth store (access token in memory)
└── types/        Shared API types
```

- **Auth** — access token in memory, refresh token in an `httpOnly` cookie; one single-flight refresh on 401.
- **Roles** — moderators and admins see a **Control room** entry in the header and mobile drawer; everyone else
  lands on the public site. Signing out hard-navigates to `/` so the protected route cannot bounce to `/login`.
- **Theme** — tokens from `/api/v1/site-config/` map to CSS variables, consumed by Tailwind v4 `@theme inline`
  utilities (`bg-surface`, `text-muted`, `bg-primary`, …).
- **States** — every data view has loading (skeleton), empty, error-with-retry and permission-denied handling.

---

## Technology stack

| Layer | Technologies |
|---|---|
| Backend | Python 3.12, Django 5.2, Django REST Framework, SimpleJWT, `drf-spectacular`, Gunicorn |
| Background | Celery 5.4 worker + beat, Redis 7 (or `manage.py collect --forever` without Redis) |
| Database | PostgreSQL 16 (Docker/production), SQLite (local development) |
| ML / NLP | scikit-learn (TF-IDF + calibrated logistic regression), joblib, extractive summaries, optional Ollama or Anthropic |
| Frontend | React 18, TypeScript 5.9, Vite 5, Tailwind CSS v4, TanStack Query v5, Zustand, React Router v6, Radix UI, Recharts, Three.js, Framer Motion |
| Serving / storage | nginx 1.27, local filesystem or S3-compatible storage (`django-storages`), optional ClamAV |

---

## Quick start

### Option 1 — Docker Compose (production-like)

Starts PostgreSQL, Redis, Django (auto-migrate, static files, seeds), Celery worker, Celery beat and nginx.

```bash
cp .env.example .env        # set DJANGO_SECRET_KEY, POSTGRES_PASSWORD, *_HOSTS, *_ORIGINS
docker compose up -d --build
docker compose exec backend python manage.py createsuperuser
docker compose exec backend python manage.py check_keys
```

| URL | Service |
|---|---|
| <http://localhost:8080> | Web app |
| <http://localhost:8080/control> | Control Room (staff) |
| <http://localhost:8080/api/v1/docs/> | Swagger UI |
| <http://localhost:8080/health/> | Health check |

Optional malware scanning: set `CLAMAV_HOST=clamav`, then `docker compose --profile scan up -d`.

> Keep `.env` comments on their own `#` lines, not inline after `KEY=` — Compose reads trailing `# text` as a value.

### Option 2 — Local development (no Docker)

Requires Python 3.12+ and Node 20+.

```bash
# Backend
cd backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements/dev.txt
cp ../.env.example ../.env           # optional; SQLite is used by default
python manage.py migrate
python manage.py seed_scamguard      # 32 categories, guides, 82 connectors, theme, homepage
python manage.py train_classifier    # build the local model
python manage.py runserver 127.0.0.1:8000
```

```bash
# Frontend (second terminal)
cd frontend
npm install
npm run dev                          # http://localhost:5173, proxies /api to :8000
```

```bash
# Collection without Redis/Celery (recommended on Windows)
cd backend
python manage.py collect --forever   # keeps polling due connectors every 60 s
```

### Option 3 — Free local LLM (Ollama)

The classifier needs no key. If you want LLM-refined categories and summaries without paying for an API:

```bash
winget install Ollama.Ollama         # or https://ollama.com/download
ollama pull qwen2.5:3b               # ~1.9 GB; gemma2:2b is lighter, qwen2.5:7b is better but slower
ollama serve                         # runs on 127.0.0.1:11434 (the Windows app starts it at login)
```

```env
AI_PROVIDER=ollama
OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5:3b
```

Restart the API server and the collector after changing `.env` (settings are read at startup).

Measured on a CPU-only laptop (12 GB RAM, no GPU): ~15–25 s per refinement. Because of that, connectors ship with
`llm_refine=false`, so the hourly collector stays fast while on-demand AI features still use the model. Re-enable
per connector in Control Room → Sources if you can accept the delay, or run on a GPU machine.

Other options: `AI_PROVIDER=anthropic` with a funded `ANTHROPIC_API_KEY` (the Claude API has no free tier), or
`AI_PROVIDER=none` for the purely local classifier.

---

## Configuration reference

Every source API key is optional: a connector without credentials stays in **Pending configuration** and produces
no fabricated data. `.env` is git-ignored — never commit it.

| Variable | Purpose | When unset |
|---|---|---|
| `DJANGO_SECRET_KEY` | Django signing key | Required in production |
| `AI_PROVIDER` | `none`, `ollama` or `anthropic` | Local classifier + extractive summaries |
| `ANTHROPIC_API_KEY` / `ANTHROPIC_MODEL` | Paid LLM refinement | Falls back to rules |
| `OLLAMA_URL` / `OLLAMA_MODEL` | Free local LLM | Ollama connectors stay unused |
| `CREDENTIALS_ENCRYPTION_KEY` | Fernet key for Control Room–stored API credentials | Keys must come from the environment |
| `COLLECTION_INTERVAL_MINUTES` | Minimum polling interval per connector | `60` |
| `YOUTUBE_API_KEY` | YouTube Data API keyword search | Channel Atom feeds still work |
| `URLHAUS_AUTH_KEY` | abuse.ch URLhaus / ThreatFox | Those feeds stay pending |
| `GOOGLE_SAFE_BROWSING_KEY` / `VIRUSTOTAL_API_KEY` | Extra URL checks | Service skipped in `/check-url` |
| `META_PAGE_ID` / `META_PAGE_ACCESS_TOKEN` | Share top alerts to your own Facebook Page | Sharing disabled |
| `CLAMAV_HOST` / `CLAMAV_PORT` | Malware scan for uploads | Uploads stay private until review |
| `USE_S3` / `S3_*` / `AWS_*` | S3, R2 or MinIO storage | Local `media/` and `private_media/` |

---

## Routes and API

### Key frontend routes

| Path | Description |
|---|---|
| `/` | Homepage: latest scam stories, trending categories, sources, awareness |
| `/alerts`, `/scam-news`, `/social-feed`, `/videos` | Collected intelligence by section, with embedded video playback |
| `/financial-fraud`, `/job-scams`, `/investment-scams`, `/phishing-alerts` | Topic-specific feeds |
| `/suspicious-websites` | Defanged threat domain list |
| `/sources` | 3D and tabbed source network across all connectors |
| `/analyzer`, `/check-url`, `/cyberaid`, `/recovery` | Analyzer, URL reputation, grounded assistant, recovery steps |
| `/report`, `/track`, `/submit-link` | Report a scam, track a report, submit a link |
| `/scams`, `/intelligence`, `/statistics`, `/community` | Taxonomy, briefs, analytics, community posts |
| `/control/*` | Protected Control Room (moderation, reviews, connectors, theme, audit) |

### API groups (`/api/v1/`)

- **Auth / users** — `auth/register/`, `auth/login/`, `auth/refresh/`, `auth/logout/`, `users/me/`
- **Intelligence / feeds** — `feed/`, `feed-home/`, `feed-stats/`, `categories/`, `intelligence/`, `news/`, `videos/`, `sources/`
- **Safety / submissions** — `reports/`, `reports/track/`, `check-url/`, `suspicious-urls/`, `link-submissions/`, `takedown/`
- **AI / analytics** — `ai/status/`, `ai/analyze/`, `assistant/`, `statistics/`, `statistics/trends/`
- **Admin / moderation** — `admin/moderation/*`, `admin/review/*`, `admin/connectors/*`, `admin/credentials/`, `admin/publishing-policy/`, `admin/classifier/`, `admin/system-health/`, `admin/audit/`, `site-config/*`

Login takes a `login` field (username **or** email), not `email`:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/login/ \
  -H 'Content-Type: application/json' \
  -d '{"login": "admin", "password": "…"}'
```

Full schema: `docs/openapi.yml`, or `/api/v1/docs/` while running.

---

## Testing

```bash
cd backend && python manage.py test tests     # fixture-backed, no network, no real keys
cd frontend && npm run typecheck && npm run build
```

Coverage includes auth, PII redaction, evidence quarantine, moderation, statistics, theme contrast and versioning,
the Bangla/English classifier, connector seeding, deduplication, publishing rules A–D, `robots.txt` compliance,
publisher autodiscovery, IMAP newsletters, link submissions, and the v7 Facebook/3D-network APIs.

Useful operational checks:

```bash
python manage.py check                 # configuration sanity
python manage.py check_keys            # which connector credentials are present
python manage.py retriage --dry-run    # what would leave the public feed under current rules
```

---

## Repository layout

```text
scam-guard-modification/
├── backend/
│   ├── config/settings/{base,dev,prod}.py    # environment-specific settings
│   ├── apps/                                 # 19 Django apps (see table above)
│   ├── tests/                                # automated tests + fixtures
│   ├── classifier_models/                    # trained model artefacts (joblib)
│   └── requirements/{base,dev,prod}.txt
├── frontend/
│   ├── src/{app,pages,features,components,services,lib,store,types}
│   ├── nginx.conf                            # SPA routing, CSP, reverse proxy
│   └── package.json
├── docs/                                     # architecture, DB, API, sources, compliance, deployment
├── logs/                                     # django.log, collector.log (local development)
├── docker-compose.yml                        # full stack (+ optional clamav profile)
└── .env.example
```

---

## Documentation

| File | Contents |
|---|---|
| [docs/PROJECT_ARCHITECTURE.md](docs/PROJECT_ARCHITECTURE.md) | System design, apps, trust-and-safety model |
| [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) | Models, relationships, indexes, public/private fields |
| [docs/API_SPECIFICATION.md](docs/API_SPECIFICATION.md) | Endpoints, auth, pagination, rate limits |
| [docs/SOURCES.md](docs/SOURCES.md) | All 82 connectors, deduplication, credentials |
| [docs/COMPLIANCE.md](docs/COMPLIANCE.md) | `robots.txt`, crawl-delay, privacy and operator rules |
| [docs/FACEBOOK.md](docs/FACEBOOK.md) | Page Plugin and Graph API sharing |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Deployment, backups, restore, monitoring |
| [docs/TESTING.md](docs/TESTING.md) | Test coverage and manual verification |
| [docs/IMPLEMENTATION_ROADMAP.md](docs/IMPLEMENTATION_ROADMAP.md) | Phase status and pre-launch checklist |

---

## Known limitations

- **Credentials.** Connectors for Facebook/Instagram, X, TikTok, Telegram, Bluesky, Reddit's API and IMAP
  newsletters stay `pending_configuration` until their keys are set. Reddit's public RSS endpoints currently
  return 403/404.
- **A 3B local model is small.** It handles the samples tested here, but Bangla nuance and long texts degrade.
  Refinement is therefore off inside automatic collection by default.
- **Legal review.** Privacy policy, terms and guidelines are drafts and require review by Bangladeshi counsel.
- **CAPTCHA.** Registration and guest reports have a honeypot and rate limits but no CAPTCHA yet.
- **Two news surfaces.** Public scam news comes from the collected intelligence feed (`/alerts`, `/scam-news`, home page). The separate `/news` page reads the `news` app's `NewsArticle` table, which stays empty until that ingestion pipeline is enabled — it is not the same data.
- **Media redaction.** Faces and numbers inside screenshots are not redacted automatically; moderators review media.
