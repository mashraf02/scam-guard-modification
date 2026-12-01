# Project architecture

## Overview

```
Browser ── React + Vite + TypeScript (TanStack Query, Tailwind tokens from /site-config)
   │  HTTPS JSON, /api/v1
   ▼
nginx ── serves the SPA, /media (moderated public copies), proxies /api and /django-admin
   │
Django REST Framework (gunicorn)
   ├── PostgreSQL       users, reports, incidents, posts, sources, theme versions, audit log
   ├── Storage          default = public media · private = evidence + unapproved post media
   └── Redis ── Celery worker + beat
                 ├── dispatch_due_jobs (every 60 s) → run_job_task
                 ├── news connectors (RSS / publisher API) → dedupe → enrich → review queue
                 ├── YouTube Data API v3 discovery + availability checks
                 ├── AI enrichment (source-grounded) → ScamIntelligence drafts
                 └── daily statistics snapshot
```

Background work never runs inside request handlers in production. The one exception is the admin **Run now** button, which runs a job immediately for diagnosis. In development, `CELERY_TASK_ALWAYS_EAGER` runs tasks inline.

## Django apps

| App | Responsibility |
|---|---|
| `core` | Shared base model (UUID, timestamps), content statuses, upload validation + ClamAV, PII redaction, signed private-file URLs, permissions, error envelope, search, JSON logging, health check, seed commands |
| `accounts` | Custom `User` with role (`user`, `moderator`, `analyst`, `admin`), suspension, profile fields; register/login/refresh/logout, email verification, password reset |
| `site_config` | Versioned `ThemeConfiguration` (draft → published → archived, rollback), WCAG contrast validation, `HomepageSection` drafts with a published snapshot, `SiteSettings` |
| `intelligence` | `ScamCategory` taxonomy (admin-managed, mergeable) and `ScamIntelligence` briefs; keyword classifier |
| `reports` | `ScamReport`, `Evidence` (private storage), `Incident` (duplicate grouping), `ReportStatusHistory`; similarity suggestions |
| `community` | `Post` (post / story), `PostMedia` (quarantined until approval), `Comment` (one reply level), `Reaction` (helpful), `SavedPost` |
| `moderation` | Unified queue, actions per content type, `ContentFlag`, `TakedownRequest`, `ModerationAction`, append-only `AuditLog` |
| `notifications` | `Notification`, `Subscription` (category alerts) |
| `analytics` | Statistics service, trends, k-anonymous geography, analyst CSV export, `DailySnapshot` |
| `news` / `video` | Source registries, ingestion runs, articles and video items |
| `integrations` | `AutomationJob`, `JobExecution`, bounded retry/backoff, quota tracking, `SocialSource` registry (not-configured state) |
| `ai_assistant` | `AIProvider` interface (Anthropic implementation), analyzer, CyberAid retrieval + answer, enrichment, optional OCR |
| `awareness` / `recovery` | Guides and checklists; recovery guides with situation-specific steps and official links |

## Trust and safety model

- **Two lifecycles.** User content uses `submitted → under_review → community_reported / verified / disputed / rejected / archived`. Collected items (news, video, AI intelligence) use `pending → approved / rejected`.
- **Nothing is public until reviewed.** Posts start `under_review` unless an admin turns on auto-publish. Reports are public only when the reporter consented **and** a moderator moved them to a public status.
- **Public and private data are separated.** The public report serializer omits the indicator, evidence, exact text and reporter identity. Text is redacted (phone, email, long numbers) on output, even if a moderator forgot to.
- **Evidence** lives in non-served storage. Access requires the reporter or a moderator, uses a 5-minute signed URL (S3 presigned URLs in production), and every moderator access is audit-logged.
- **Post media** is uploaded to private storage and copied to public storage only on approval; rejection deletes the public copy.
- **AI never writes facts.** Enrichment sees only the publisher's title and excerpt and must flag insufficient evidence; on failure or without a key, no summary is stored. Analyzer output is labelled as an assessment with limitations. CyberAid answers only from approved knowledge and says when it doesn't know.
- **Statistics are derived, not entered.** Raw submissions, duplicate-linked submissions, distinct incidents and verified incidents are separate figures; reported vs confirmed losses are separate; location groups smaller than `STATS_MIN_GROUP_SIZE` are merged.

## Frontend

- **Theme engine.** `/api/v1/site-config/` returns published tokens; `lib/theme.ts` maps them to CSS variables (`--sg-*`). Tailwind v4 `@theme inline` maps utilities (`bg-surface`, `text-muted`, `bg-primary`…) to those variables, so a publish re-themes the whole app without a rebuild. The Theme Studio previews drafts by scoping the same variables to a container.
- **Auth.** Access token in memory (Zustand); refresh token in an httpOnly cookie scoped to `/api/v1/auth/`; the Axios interceptor performs one single-flight refresh on 401.
- **Data.** TanStack Query hooks in `services/queries.ts`; infinite scrolling for the community feed.
- **Routing.** Route-level code splitting; Recharts loads only on the Statistics page.
- **States.** Every data view has loading (skeleton), empty, error (with retry) and permission-denied handling; an error boundary isolates page crashes.
