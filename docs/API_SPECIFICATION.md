# API specification

Base path `/api/v1/`. Interactive OpenAPI docs at `/api/v1/docs/`; raw schema at `/api/v1/schema/` (also exported to `docs/openapi.yml`).

## Conventions

- **Auth:** `Authorization: Bearer <access>` (15-minute token). The refresh token is an httpOnly cookie set by login/register and rotated by `POST /auth/refresh/`; reused refresh tokens are rejected (blacklist).
- **Pagination:** `?page=&page_size=` (max 50) → `{count, next, previous, results}`.
- **Filtering/search:** `?search=`, `?ordering=` and per-endpoint filters listed below.
- **Errors:** always `{"error": {"code", "message", "fields?"}}` with the appropriate HTTP status.
- **Rate limits:** anonymous 120/min, user 300/min, auth endpoints 10/min, report submission 20/hour (5/hour for guests), AI endpoints 20/min.

## Groups

| Group | Endpoints |
|---|---|
| Auth | `POST auth/register/` `auth/login/` (username or email) `auth/refresh/` `auth/logout/` `auth/verify-email/` `auth/verify-email/resend/` `auth/password-reset/` `auth/password-reset/confirm/` |
| Users | `GET/PATCH users/me/` |
| Site config | `GET site-config/` (public tokens, homepage, settings; `?preview=1` for admins) · admin: `site-config/themes/` CRUD, `themes/validate/`, `themes/presets/`, `themes/{id}/publish/`, `themes/{id}/duplicate/`, `GET/PUT site-config/homepage/`, `POST site-config/homepage/publish/`, `GET/PATCH site-config/settings/` |
| Categories | `GET categories/` (`?trending=1`), `categories/{slug}/`, `categories/{slug}/intelligence/` |
| Intelligence | `GET intelligence/` (`?category=&source_type=`), `intelligence/{id}/` |
| Reports | `POST reports/` (multipart; `uploads[]` ≤5; guests need `guest_email`), `GET reports/` (public, redacted; `?category=&channel=&division=&status=`), `GET reports/{id}/` (private view for reporter/moderator), `GET reports/mine/`, `GET reports/track/?code=&email=`, `GET reports/{id}/evidence/{eid}/url/`, `GET reports/{id}/similar/` (moderator) |
| Private files | `GET files/?t=<signed token>` (5-minute expiry) |
| Posts | `GET/POST posts/` (`?kind=post|story&category=&sort=helpful&mine=1`), `GET/PATCH/DELETE posts/{id}/`, `POST posts/{id}/helpful/`, `POST posts/{id}/save/`, `GET posts/saved/`, `POST posts/{id}/flag/`, `GET/POST posts/{id}/comments/` |
| Comments | `DELETE comments/{id}/`, `POST comments/{id}/flag/` |
| News / videos | `GET news/` (`?category=&search=`), `GET videos/` |
| Awareness | `GET awareness/` (`?kind=&category=&is_featured=`), `awareness/{slug}/` |
| Recovery | `GET recovery/`, `recovery/{slug}/?situation=` |
| Statistics | `GET statistics/` (`?period=today|7d|30d|90d|ytd|all|custom&from=&to=&category=a,b&division=&district=&status=&channel=`), `GET statistics/trends/?granularity=day|week|month|quarter|year`, `GET statistics/export.csv` (analyst+) |
| AI | `GET ai/status/`, `POST ai/analyze/` (`input_type=text|url|email|screenshot`, `content` or `file`), `POST assistant/` (`message`, `conversation?`, `session_key?`) |
| Search | `GET search/?q=` |
| Notifications | `GET notifications/`, `GET notifications/unread/`, `POST notifications/read_all/`, `POST notifications/{id}/read/`, `GET/POST notifications/subscriptions/` |
| Takedown | `POST takedown/` (public) · moderators: list, `PATCH takedown/{id}/` |
| Admin – moderation | `GET admin/moderation/queue/?type=reports|posts|flags|news|videos|intelligence`, `GET admin/moderation/counts/`, `POST admin/moderation/{report|post|comment|flag|news|video|intelligence}/{id}/` with `action` (`review`, `approve`, `verify`, `dispute`, `reject`, `archive`, `redact`, `link_incident`, `hide`, `hide_target`) and optional `note`, `public_summary`, `incident`, `confirmed_loss`, `summary` |
| Admin – automation | `admin/jobs/` (list, PATCH enabled/interval), `POST admin/jobs/{id}/run/`, `GET admin/jobs/{id}/executions/`, `admin/news-sources/` CRUD, `admin/youtube-channels/` CRUD, `GET admin/integrations/status/` |
| Admin – audit | `GET admin/audit/` |
| Feed (v4) | `GET feed/` published items only (`?section=alerts|news|social|videos|official|financial|jobs|investment|phishing&category=&source_type=&platform=&language=bn|en&label=source|ai_detected|verified&verified=1&q=`), `GET feed/{id}/`, `GET feed-home/` (all homepage blocks), `GET feed-stats/?days=30` |
| Suspicious URLs (v4) | `GET suspicious-urls/` (`?threat_type=&brand=&q=`; defanged only), `POST check-url/` (`url`; 20/hour anonymous) |
| Link submissions (v5) | `POST link-submissions/` (`url`, `description` ≥15 chars, `consent: true`, optional `category`, `contact_email`; 10/hour anonymous, 30/hour signed in; duplicates of an open submission return the same `code`), `GET link-submissions/track/?code=LS-XXXXXX` (status only) · moderators: `GET admin/submissions/?status=open|approved|rejected|spam|duplicate|all&platform=`, `POST admin/submissions/{id}/act/` with `action` = `approve` (`title`, `summary`, `category`, `note`), `reject` (`not_scam`), `spam`, `duplicate` (`duplicate_of`), `reprocess` |
| Sources (v4) | `GET sources/` (public transparency list: name, kind, status, last success) |
| Admin – collection (v4) | `admin/connectors/` CRUD (config, interval ≥5, trust tier, enabled; secrets rejected in config), `POST admin/connectors/{id}/run/`, `GET admin/connectors/{id}/tasks/`, `GET admin/collector-tasks/?status=failed,rate_limited&connector=`, `admin/platforms/` CRUD, `GET admin/connector-types/`, `GET/POST/DELETE admin/credentials/` (status only; values never returned), `POST admin/resolve-youtube/` (`value` = @handle, URL or UC… id), `GET/PATCH admin/publishing-policy/`, `GET/POST admin/classifier/` (status / retrain), `GET admin/system-health/` |
| Moderator – AI review (v4) | `GET admin/review/?status=held|ai_detected|published|rejected|all`, `POST admin/review/{id}/act/` with `action` = `approve`, `reject` (`not_scam: true` adds a negative training example), `remove`, `restore`, `recategorize` (`category`; adds a training example), `edit_summary` (`summary`, `title`), `verify` (`evidence[]` required), `dispute`, `mark_duplicate` (`duplicate_of`); `GET admin/review/{id}/history/`, `admin/keywords/` CRUD |
| Ops | `GET /health/` (database check) |

## Permissions summary

| Role | Can |
|---|---|
| Visitor | Read public content, submit a guest report, use analyzer and CyberAid |
| User | + post, comment, react, save, flag, view own private reports and evidence, subscribe to alerts |
| Analyst | + CSV export of anonymised aggregates |
| Moderator | + moderation queue and actions, private report view, evidence access (audit-logged), takedown handling |
| Admin | + Theme Studio, homepage builder, settings, automation, sources, audit log, Django admin |

All checks are enforced on the server, not only by hiding UI.
