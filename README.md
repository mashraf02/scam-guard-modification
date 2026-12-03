# ScamGuard

**See the scam. Understand the trick. Protect the next person.**

ScamGuard is a Bangladesh-focused scam intelligence, community reporting, and victim-assistance platform built with **Django REST Framework** and **React (Vite, TypeScript, Tailwind CSS v4, Three.js)**.

It combines community scam reporting (with private evidence quarantine and PII redaction), a local **Bangla + English + Banglish** machine-learning classifier across **32 scam categories**, an interactive **URL/text/screenshot analyzer**, **CyberAid** grounded recovery assistant, and automated **hourly threat intelligence collection** from **82 seeded connectors** across Bangladeshi newspapers, TV news websites, YouTube channels, official advisories (BGD e-GOV CIRT), Google News, GDELT, Reddit, Mastodon, Bluesky, email newsletters, and public phishing feeds.

> **Repository:** <https://github.com/mashraf02/scam-guard-modification>

---

## Key Capabilities & Version Highlights

- **Bilingual Scam Classifier (`apps/classifier`)**: Local scikit-learn TF-IDF + Logistic Regression model trained on Bangla, English, and Banglish scam corpora across **32 Bangladesh-relevant categories** (e.g., `bkash-scam`, `nagad-scam`, `rocket-scam`, `facebook-marketplace`, `fake-facebook-page`, `job-recruitment`, `freelancing-scam`, `investment`, `cryptocurrency-scam`, `phishing`, `otp-pin-fraud`, `fake-loan`, `courier-scam`, `visa-immigration`, etc.). Runs with zero external API keys; optional Anthropic or Ollama LLMs refine summaries when configured.
- **Automated Hourly Aggregation (`apps/collector`, `apps/sources`)**: 82 pre-seeded connectors across 19+ Bangladeshi newspapers and TV sites, YouTube channel Atom feeds & Data API v3 search, BGD e-GOV CIRT, GDELT DOC 2.0, Reddit RSS, OpenPhish, Phishing.Database, PhishStats, URLhaus, ThreatFox, Mastodon, Bluesky, and IMAP newsletters.
- **v7 — Live 3D Source Network (`/sources` & Homepage)**: Interactive `three.js` (`@react-three/fiber` / `@react-three/drei`) 3D visualization showing newspapers, TV outlets, YouTube channels, Facebook Pages, social feeds, threat feeds, and official bodies orbiting the ScamGuard core, with tabs for each group, embedded YouTube playback (`youtube-nocookie.com`), and graceful fallback for non-WebGL / reduced-motion environments.
- **v7 — Meta-Compliant Facebook Integration**: Displays official Bangladeshi cyber-safety Pages via Meta's **Page Plugin** (no scraping, no token needed) and optionally shares top high-confidence alerts to your own Facebook Page via Graph API v21.0 (`META_PAGE_ID` + `META_PAGE_ACCESS_TOKEN`, capped by `META_PAGE_MAX_POSTS_PER_DAY`). See [docs/FACEBOOK.md](docs/FACEBOOK.md).
- **v5/v6 — Direct Publisher Collection & Public Link Submissions (`/submit-link`)**: `robots.txt`-compliant RSS autodiscovery and Google News sitemaps (`news_site`), authorized IMAP newsletter ingestion with DMARC/SPF+DKIM checks, and a public link-submission queue (`LS-XXXXXX` tracking code) for Facebook, Instagram, TikTok, YouTube, X, Telegram, Threads, Reddit, and suspicious websites.
- **Victim Assistance & Community Reporting**:
  - Multi-step scam report form (`/report`) supporting authenticated and guest submissions (`R-XXXXXXXX` tracking code), private evidence uploads (non-served storage + 5-minute signed URLs + optional ClamAV scan), and automatic PII redaction.
  - Scam Analyzer (`/analyzer`) with look-alike domain detection and optional Tesseract OCR, URL reputation checker (`/check-url`), CyberAid grounded assistant (`/cyberaid`), and step-by-step Recovery Center (`/recovery`).
  - Control Room (`/control`) for moderators and admins: moderation queue, AI review, link submission review, Theme Studio (live CSS token versioning & WCAG contrast validation), Homepage Builder, Automation & Connector Logs, and append-only Audit Log.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Backend** | Python 3.12+, Django 5.2, Django REST Framework, SimpleJWT (in-memory access + `httpOnly` cookie refresh), `drf-spectacular` (OpenAPI/Swagger), Gunicorn |
| **Task Queue & Cache** | Celery 5.4 (Worker + Beat), Redis 7 |
| **Database** | PostgreSQL 16 (Docker/production), SQLite (local development) |
| **ML & NLP** | `scikit-learn` (TF-IDF + Logistic Regression), `joblib`, extractive summarization, optional Anthropic Claude / local Ollama |
| **Frontend** | React 18, TypeScript 5, Vite 5, Tailwind CSS v4, TanStack Query v5, Zustand, React Router v6, Radix UI primitives, Recharts, Three.js (`@react-three/fiber`, `@react-three/drei`), Framer Motion |
| **Reverse Proxy & Storage** | Nginx 1.27 (SPA + `/api/` + `/media/` + `/static/` + CSP/security headers), local disk or S3-compatible object storage (`django-storages`), optional ClamAV malware scanner |

---

## Publishing & Trust Rules

Every collected or submitted item follows strict provenance and verification rules before becoming public:

| Rule | Trigger / Source | Public Label |
|---|---|---|
| **Rule A** | Official or established news/government connectors with relevance >= `0.55` | `Reported by source` (auto-published with link to original) |
| **Rule B** | Community/social connectors with relevance >= `0.75` | `AI detected · under review` |
| **Rule C** | Public scam reports & `/submit-link` submissions | Held privately until moderator approval (`Community report · reviewed`) |
| **Rule D** | Moderator attaches supporting evidence and marks **Verify** | `Verified` |
| **Held** | Below threshold, non-Bangladesh (when filter enabled), or auto-publish disabled | Not public (queued in Control Room → AI review) |

---

## Quick Start

### Option 1: Docker Compose (Recommended, Production-Like Stack)

Starts PostgreSQL 16, Redis 7, Django (`gunicorn`, auto-migrates, collects static files, and seeds categories/sources/theme), Celery worker, Celery beat, and Nginx serving the built React SPA.

1. **Create `.env` from `.env.example`:**
   ```bash
   cp .env.example .env
   ```
   Set at least `DJANGO_SECRET_KEY` (50+ characters), `POSTGRES_PASSWORD`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, and `FRONTEND_URL`.
   > **Note for Docker Compose:** Keep `.env` comments on their own `#` lines above variables rather than inline after `KEY=`, because Docker Compose `env_file` reads trailing `# text` on empty `KEY=` lines as literal string values.

2. **Build and start all services:**
   ```bash
   docker compose up -d --build
   ```

3. **Create an admin user (optional for Control Room access):**
   ```bash
   docker compose exec backend python manage.py createsuperuser
   ```

4. **Check configured API keys & trigger initial collection (optional):**
   ```bash
   docker compose exec backend python manage.py check_keys
   docker compose exec backend python manage.py set_collection_interval --run-now
   ```

5. **Access the running application:**
   - **Web App:** <http://localhost:8080>
   - **Live Source Network (3D):** <http://localhost:8080/sources>
   - **Control Room (Admin/Moderator):** <http://localhost:8080/control>
   - **Interactive API Docs (Swagger):** <http://localhost:8080/api/v1/docs/>
   - **OpenAPI Schema:** <http://localhost:8080/api/v1/schema/>
   - **Django Admin:** <http://localhost:8080/django-admin/>
   - **Health Check:** <http://localhost:8080/health/>

Optional ClamAV malware scanning profile:
```bash
# Set CLAMAV_HOST=clamav in .env first
docker compose --profile scan up -d
```

---

### Option 2: Local Development (No Docker Required)

Uses SQLite automatically and runs Celery tasks inline (`CELERY_TASK_ALWAYS_EAGER=True`).
**Requirements:** Python 3.12+, Node.js 20+.

#### 1. Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate              # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements/dev.txt
cp ../.env.example ../.env             # optional for local dev
python manage.py migrate
python manage.py seed_scamguard        # seeds 32 categories, guides, recovery links, 82 connectors, theme, homepage
python manage.py train_classifier      # builds the local Bangla/English/Banglish ML model
python manage.py runserver             # http://127.0.0.1:8000
```

**Optional dev-only demo data** (refuses to run when `DEBUG=False`):
```bash
python manage.py seed_demo             # creates [Demo] reports, posts, news & accounts
python manage.py seed_feed_demo        # creates 6 [DEMO] feed items (clear with --clear)
```
Demo credentials created by `seed_demo` (password `ChangeMe!2026` for all three):
- `admin` (Admin role)
- `moderator` (Moderator role)
- `demo_user` (Standard user role)

**Collect real data immediately (without waiting for Celery Beat):**
```bash
python manage.py shell -c "from apps.collector.tasks import dispatch_due_connectors as d; print(d())"
# Or keep a local collection loop running without Redis/Celery:
python manage.py collect --forever
```

**Running Celery separately on Windows (if using Redis locally):**
```bash
celery -A config worker --pool=solo -l info
celery -A config beat -l info
```

#### 2. Frontend (new terminal)
```bash
cd frontend
npm install                            # Windows PowerShell (if script execution restricted): npm.cmd install
npm run dev                            # http://localhost:5173 (proxies /api to http://127.0.0.1:8000)
```

---

## Application Routes & API Overview

### Key Frontend Routes
| Path | Description |
|---|---|
| `/` | Homepage with live scam feed blocks, 3D source network preview, and category highlights |
| `/alerts`, `/scam-news`, `/social-feed`, `/videos` | Curated feeds by channel (embedded YouTube playback on `/videos`) |
| `/financial-fraud`, `/job-scams`, `/investment-scams`, `/phishing-alerts` | Topic-specific scam feeds |
| `/suspicious-websites`, `/check-url` | Defanged threat domain list and multi-service URL safety checker |
| `/sources` | Interactive 3D & tabbed Source Network map across all 82 connectors |
| `/report`, `/track`, `/submit-link` | Victim scam report submission, report tracker, and public social/web link submission |
| `/analyzer`, `/cyberaid`, `/recovery`, `/awareness` | AI/rule-based scam analyzer, grounded assistant, recovery checklists, awareness guides |
| `/scams`, `/intelligence`, `/statistics`, `/community`, `/stories` | Taxonomy explorer, intelligence briefs, k-anonymous analytics, community posts & stories |
| `/control/*` | Protected Moderator & Admin Control Room (Moderation, AI Review, Submissions, Sources, Automation, Logs, Theme Studio, Homepage Builder, Audit Log) |

### Core API Endpoint Groups (`/api/v1/`)
- **Auth & Users:** `auth/register/`, `auth/login/`, `auth/refresh/`, `auth/logout/`, `auth/verify-email/`, `auth/password-reset/`, `users/me/`
- **Intelligence & Feeds:** `feed/`, `feed-home/`, `feed-stats/`, `categories/`, `intelligence/`, `news/`, `videos/`, `sources/`, `social-embeds/`
- **Safety & Submissions:** `reports/`, `reports/track/`, `check-url/`, `suspicious-urls/`, `link-submissions/`, `link-submissions/track/`, `takedown/`
- **AI & Analytics:** `ai/status/`, `ai/analyze/`, `assistant/`, `statistics/`, `statistics/trends/`, `statistics/export.csv`
- **Admin & Moderation:** `admin/moderation/*`, `admin/review/*`, `admin/submissions/*`, `admin/connectors/*`, `admin/credentials/`, `admin/publishing-policy/`, `admin/classifier/`, `admin/system-health/`, `admin/audit/`, `site-config/*`

Full OpenAPI specification: `docs/openapi.yml` or `/api/v1/docs/` when running.

---

## Environment Configuration Reference

All source API keys are **optional** — connectors without keys remain cleanly in **Pending configuration** status and produce no fabricated data. Never commit `.env` (it is git-ignored).

| Variable | Purpose | Behavior When Unset |
|---|---|---|
| `DJANGO_SECRET_KEY` | Django cryptographic signing key | Required in production |
| `POSTGRES_PASSWORD` | PostgreSQL password used by Docker Compose | Defaults to `scamguard` in compose |
| `AI_PROVIDER` | `none`, `anthropic`, or `ollama` | `none` uses local scikit-learn classifier + extractive summaries |
| `ANTHROPIC_API_KEY` | Enables Anthropic LLM refinement & AI analysis | Falls back to transparent rule checks & quoted guides |
| `CREDENTIALS_ENCRYPTION_KEY` | Fernet key for Control Room-stored API keys | Keys can only be supplied via environment variables |
| `COLLECTION_INTERVAL_MINUTES` | Minimum connector polling interval (default `60`) | `60` minutes |
| `YOUTUBE_API_KEY` | Keyword search across YouTube (3 searches/hr, quota-guarded) | Channel Atom feeds still work with no key |
| `URLHAUS_AUTH_KEY` | abuse.ch URLhaus & ThreatFox API key | URLhaus / ThreatFox stay `Pending configuration` |
| `GOOGLE_SAFE_BROWSING_KEY` | Google Safe Browsing lookup in **Check a URL** | Service skipped in URL check |
| `VIRUSTOTAL_API_KEY` | VirusTotal URL check (capped at 4/min, 480/day, 1h cache) | Service skipped in URL check |
| `META_PAGE_ID` / `META_PAGE_ACCESS_TOKEN` | Auto-share top alerts to your own Facebook Page | Auto-sharing disabled (`META_PAGE_MAX_POSTS_PER_DAY=6`) |
| `META_OEMBED_TOKEN` | Preview submitted Facebook/Instagram links | Moderators review submitted links manually |
| `META_ACCESS_TOKEN`, `THREADS_ACCESS_TOKEN`, `X_BEARER_TOKEN`, `TIKTOK_CLIENT_KEY`, `TELEGRAM_BOT_TOKEN`, `BLUESKY_HANDLE`, `PHISHTANK_APP_KEY`, `NEWSLETTER_IMAP_*` | Platform-specific connectors | Affected connectors remain `Pending configuration` |
| `CLAMAV_HOST` / `CLAMAV_PORT` | Malware scanning for uploaded evidence/media | Uploads marked `skipped` and kept private until moderator review |
| `USE_S3`, `S3_*`, `AWS_*` | S3 / Cloudflare R2 / MinIO object storage | Local filesystem storage (`media/` & `private_media/`) |

---

## Testing & Build Verification

### Backend Tests (87 tests, fixture-backed, no network required)
```bash
cd backend
python manage.py test tests
```
Inside Docker (running in a clean environment so `.env` credentials do not override test isolation):
```bash
docker compose exec -T backend env -i PATH=/usr/local/bin:/usr/bin:/bin HOME=/home/app DJANGO_SETTINGS_MODULE=config.settings.dev python manage.py test tests
```
Covers auth, privacy/PII redaction, upload quarantine, moderation, statistics, theme contrast/versioning, Bangla/English classifier, 82-source connector seeding, deduplication, publishing rules A–D, robots.txt/ToS compliance, publisher autodiscovery, IMAP newsletters, link submissions, and v7 Facebook/3D network APIs.

### Frontend Typecheck & Production Build
```bash
cd frontend
npm run typecheck
npm run build
```

---

## Project Structure & Documentation

```text
scam-guard-modification/
├── backend/
│   ├── config/settings/{base,dev,prod}.py   # Environment-specific Django configuration
│   ├── apps/
│   │   ├── accounts/        # Custom User, roles, cookie-based JWT auth, email verification
│   │   ├── reports/         # ScamReport, private Evidence, Incident grouping, status history
│   │   ├── community/       # Posts, stories, quarantined PostMedia, comments, reactions, saves
│   │   ├── moderation/      # Unified queue, actions, flags, takedowns, append-only AuditLog
│   │   ├── intelligence/    # ScamCategory taxonomy, ScamIntelligence briefs, URL checker
│   │   ├── analytics/       # Derived statistics, trends, k-anonymous geography, CSV export
│   │   ├── sources/         # SourcePlatform, SourceConnector, encrypted Credentials, SocialEmbed, Facebook Page share
│   │   ├── collector/       # Keyless/keyed connectors, webpolicy (robots.txt), pipeline, Celery tasks
│   │   ├── classifier/      # Local Bangla/English TF-IDF + Logistic Regression model & attribute extractor
│   │   ├── scams/           # ScamPost, DuplicateRecord, AdminReview, PublishingPolicy, LinkSubmission
│   │   ├── ai_assistant/    # AIProvider abstraction, analyzer, CyberAid, enrichment, optional OCR
│   │   ├── site_config/     # Theme Studio (versioned tokens) & Homepage Builder
│   │   └── awareness/, recovery/, notifications/, news/, video/, integrations/, core/
│   └── tests/               # 87 automated tests + fixtures
├── frontend/
│   ├── src/
│   │   ├── app/             # Router, error boundary, query/auth providers
│   │   ├── pages/           # Public pages, feeds (/alerts, /sources, ...), and control/ room
│   │   ├── features/        # 3D Source Network (three.js), cards, community, home showcase
│   │   ├── components/      # Layout & shadcn-style UI primitives
│   │   ├── services/        # TanStack Query hooks
│   │   ├── lib/             # Axios API client & dynamic theme engine
│   │   └── store/           # Zustand auth store
│   └── nginx.conf           # SPA routing, CSP/security headers, reverse proxy
├── docs/                    # Architecture, DB, API, Compliance, Sources, Facebook, Deployment, Testing
├── docker-compose.yml       # Full 6-service stack (+ optional clamav profile)
└── .env.example             # Environment variable template
```

| Documentation | Contents |
|---|---|
| [docs/PROJECT_ARCHITECTURE.md](docs/PROJECT_ARCHITECTURE.md) | System design, Django apps, data flow, trust & safety model |
| [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) | Models, relationships, indexes, public vs. private field separation |
| [docs/API_SPECIFICATION.md](docs/API_SPECIFICATION.md) | Endpoint groups, authentication, pagination, rate limits ([docs/openapi.yml](docs/openapi.yml)) |
| [docs/SOURCES.md](docs/SOURCES.md) | All 82 connectors, deduplication, publishing rules A–D, required credentials |
| [docs/FACEBOOK.md](docs/FACEBOOK.md) | Official Page Plugin & Graph API Page-sharing setup |
| [docs/COMPLIANCE.md](docs/COMPLIANCE.md) | `robots.txt`, crawl-delay, no-scraping enforcement, privacy & operator rules |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Production deployment, backups, restore, monitoring, launch checklist |
| [docs/TESTING.md](docs/TESTING.md) | Test coverage details and manual collector verification commands |
| [docs/IMPLEMENTATION_ROADMAP.md](docs/IMPLEMENTATION_ROADMAP.md) | Implementation phase status and pre-launch checklist |
