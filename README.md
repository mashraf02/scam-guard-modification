# ScamGuard

**See the scam. Understand the trick. Protect the next person.**

A Bangladesh-focused scam intelligence, community reporting and victim-assistance platform.
Django REST API + React (Vite, TypeScript, Tailwind, shadcn-style components).

**v4/v5 add automated aggregation:** 82 connectors across Bangladeshi newspapers, TV news sites, YouTube, official
advisories (BGD e-GOV CIRT), Google News, GDELT, Reddit and cybersecurity feeds. Items are language-detected
(Bangla/English/Banglish), de-duplicated, classified by a local Bangla+English ML model into 32 scam categories,
and published under explicit rules (source-reported / AI-detected / verified). **Most sources work with no API key**,
and YouTube videos play directly on the site.
v5 adds direct publisher collection (RSS autodiscovery and news sitemaps, robots.txt-respecting), more keyless threat
feeds, authorised email newsletters, Mastodon/Bluesky, and a public **Submit a scam link** form for Facebook, Instagram,
TikTok, YouTube, X and other links that stays under moderator review. See [docs/COMPLIANCE.md](docs/COMPLIANCE.md).

| Doc | What's in it |
|---|---|
| [docs/PROJECT_ARCHITECTURE.md](docs/PROJECT_ARCHITECTURE.md) | System design, apps, data flow, trust model |
| [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) | Models, relationships, indexes, public vs private data |
| [docs/API_SPECIFICATION.md](docs/API_SPECIFICATION.md) | Endpoint groups, auth, errors (full spec: `/api/v1/docs/`) |
| [docs/IMPLEMENTATION_ROADMAP.md](docs/IMPLEMENTATION_ROADMAP.md) | Phase status against the blueprint, known limitations |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Production setup, backups and restore, launch checklist |
| [docs/SOURCES.md](docs/SOURCES.md) | Every source, how it's collected, what access it needs, publishing rules |
| [docs/COMPLIANCE.md](docs/COMPLIANCE.md) | What ScamGuard will and won't collect, and how robots.txt, terms, copyright and privacy are enforced |
| [docs/TESTING.md](docs/TESTING.md) | What the tests cover and how to check the collector by hand |

## Run it hourly, automatically

Every connector runs at least every `COLLECTION_INTERVAL_MINUTES` (default **60**). New scam news, videos and threat
links are classified and **published automatically** with their source link (rules A/B); public submissions wait
for a moderator.

1. Put your keys in `.env` at the project root (copy `.env.example`). **Never commit `.env`**: it is git-ignored.
2. Check them: `cd backend && python manage.py check_keys`
3. Set everything to hourly and start now: `python manage.py set_collection_interval --run-now`
4. Keep it running:
   - **Docker (recommended):** `docker compose up -d`. Starts PostgreSQL, Redis, the Celery worker and Celery Beat.
   - **Laptop without Docker/Redis:** `python manage.py collect --forever` (one terminal) + `python manage.py runserver`.
   - Celery on Windows: `celery -A config worker --pool=solo -l info` and `celery -A config beat -l info`.

The YouTube API connector does 3 searches an hour (≈7,300 of the free 10,000 daily units) and pauses itself before
the quota runs out. VirusTotal checks are capped at 4/minute and 480/day, and repeat checks of a link are cached for
an hour. A connector waiting for a key re-checks every hour, so a key added to `.env` is picked up on its own.

## Quick start (local, no Docker)

Requirements: Python 3.12+, Node 20+.

```bash
# 1. Backend
cd backend
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements/dev.txt
cp ../.env.example ../.env                                 # optional for local dev
python manage.py migrate
python manage.py seed_scamguard      # categories, guides, recovery links, sources, theme, homepage
python manage.py train_classifier    # builds the local Bangla/English model (also auto-trains on first use)
python manage.py seed_demo           # OPTIONAL, dev only: [Demo]-labelled content + logins
python manage.py seed_feed_demo      # OPTIONAL, dev only: 6 [DEMO] feed items (remove with --clear)
python manage.py runserver           # http://127.0.0.1:8000

# Collect real data now (instead of waiting for the scheduler):
python manage.py shell -c "from apps.collector.tasks import dispatch_due_connectors as d; print(d())"

# 2. Frontend (new terminal)
cd frontend
npm install
npm run dev                          # http://localhost:5173 (proxies /api to :8000)
```

Locally, SQLite is used and Celery tasks run inline, so no Redis is needed.
`seed_demo` creates `admin`, `moderator` and `demo_user` (password `ChangeMe!2026`). It refuses to run when `DEBUG` is off.

## Docker (production-like)

```bash
cp .env.example .env    # set DJANGO_SECRET_KEY, POSTGRES_PASSWORD, hosts
docker compose up --build
docker compose exec backend python manage.py createsuperuser
# open http://localhost:8080   ·   Control room: /control   ·   API docs: /api/v1/docs/
```

Services: PostgreSQL, Redis, Django (gunicorn), Celery worker, Celery beat, nginx + React build.
Optional ClamAV: `docker compose --profile scan up` and set `CLAMAV_HOST=clamav`.

## Tests

```bash
cd backend && python manage.py test tests      # 77 tests: auth, privacy, uploads, moderation, statistics,
                                               # theme, classifier (bn/en), connectors, dedupe, publishing
                                               # rules, scheduling, retries, credentials, feed + admin APIs,
                                               # robots.txt/ToS policy, publisher sites, newsletters, submissions
cd frontend && npm run typecheck && npm run build
```

## Where things are

```
backend/
  config/settings/{base,dev,prod}.py   environment-specific settings
  apps/accounts        users, roles, cookie-based JWT auth, email verification, password reset
  apps/reports         scam reports, private evidence, incidents (duplicate grouping), status history
  apps/community       posts, stories, media quarantine, comments, helpful reactions, saves
  apps/moderation      queue, actions, content flags, takedown requests, audit log
  apps/intelligence    categories, reviewed intelligence briefs, keyword classifier
  apps/analytics       database-derived statistics, k-anonymous geography, CSV export, snapshots
  apps/sources         SourcePlatform, SourceConnector (health, quota), encrypted Credential, admin + public APIs
  apps/collector       connectors/ (feeds.py keyless, apis.py keyed), pipeline.py, Celery tasks, MonitoringTask
  apps/classifier      engine.py (TF-IDF + logistic regression, bn/en), extract.py (attributes, summaries), llm.py
  apps/scams           ScamPost, DuplicateRecord, AdminReview, PublishedContent, PublishingPolicy, feed + review APIs
  apps/news, video     v3 RSS/publisher-API and YouTube connectors (kept; `migrate_legacy_sources` copies them)
  apps/integrations    automation jobs, retries, quota tracking, connector status
  apps/ai_assistant    provider abstraction, scam analyzer, CyberAid, enrichment, optional OCR
  apps/awareness, recovery, notifications, site_config (Theme Studio + homepage builder), core
  tests/
frontend/src/
  app/ (router, providers)  pages/ (public pages)  pages/control/ (Control room)
  components/ui (primitives)  features/ (cards, community)  services/ (TanStack Query hooks)
  lib/ (api client, theme engine)  store/ (auth)  styles/ (tokens)  types/
```

## Configuration that changes behaviour

| Variable | Without it |
|---|---|
| `ANTHROPIC_API_KEY` | Analyzer uses transparent rule checks; CyberAid answers by quoting matching guides; no AI summaries are generated (never invented). |
| `YOUTUBE_API_KEY` | Channel feeds (Somoy, Jamuna, Channel 24, NTV, Independent, bdnews24, TBS) still work with no key; only keyword search across all of YouTube is pending. |
| `AI_PROVIDER` / `ANTHROPIC_API_KEY` / Ollama | The local classifier does all classification; summaries are extractive (taken from the source's own text). |
| `CREDENTIALS_ENCRYPTION_KEY` | API keys can only be set through environment variables, not from the Control Room. |
| Other source keys (Meta, X, TikTok, Telegram, URLhaus, VirusTotal…) | That connector stays **Pending configuration** and produces no data. Nothing is faked. |
| `CLAMAV_HOST` | Uploads are marked `skipped` and stay private until a moderator approves the content. |
| SMTP settings | Emails print to the server console. |
| `USE_S3` | Files are stored on local disk (private evidence in a non-served directory). |
