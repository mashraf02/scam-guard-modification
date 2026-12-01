# Implementation roadmap and status

Status against the ScamGuard blueprint. **Done** means implemented and covered by tests or verified in the browser.

## Phase 1: Foundation and UI · Done

- Django + DRF with dev/prod settings, PostgreSQL via `DATABASE_URL`, Celery/Redis, OpenAPI docs, JSON logs, request IDs, health check
- React + Vite + TypeScript, Tailwind v4 tokens, shadcn-style primitives, responsive navigation, route-level code splitting
- Cookie-based JWT auth, email verification, password reset, roles
- Theme Studio: colour pickers for every supported token, typeface, radius, density, mode; live preview; WCAG contrast checks (client and server); drafts, publish, version history, rollback
- Homepage builder: enable/disable, reorder, edit titles and descriptions, preview, publish

## Phase 2: Community and reporting · Done

- Multi-step report form with private evidence, consent, anonymity, honeypot, guest reporting with tracking code
- Community feed and victim stories: text, images, short video, YouTube/external links, comments with replies, helpful reactions, saves, flags, anonymous display, content warnings, infinite scroll
- Moderation queue for reports, posts, flags, news, videos and intelligence; redaction; status history; notifications to authors
- Media quarantine, file signature/MIME/size validation, ClamAV integration point, signed evidence URLs, audit log

## Phase 3: Intelligence and statistics · Done

- Category explorer and detail pages (pattern, warning signs, prevention, related reports, news, guides, alerts)
- Intelligence briefs with sources and AI labels
- Incident grouping with similarity suggestions; separate raw / duplicate / distinct / verified counts; reported vs confirmed losses
- Statistics with period, custom range, category, division, district, status and channel filters; daily → yearly trends; k-anonymous geography; analyst CSV export

## Phase 4: External automation · Done (credentials needed to go live)

- RSS and configurable publisher-API connectors with scam filtering, canonical-URL and fingerprint dedupe, review queue, auto-publish only for high-trust sources
- YouTube Data API v3 via uploads playlist, embeddability/availability checks, quota tracking, original embedded player with fallback link
- Automation center: enable/disable, intervals, run now, history, bounded retries with backoff, explicit **not configured** states
- Social sources registry shows **not configured**; no scraping is implemented by design

## Phase 5: AI and recovery · Done

- Provider abstraction (Anthropic implementation); every AI path has a safe fallback
- Analyzer for text, URL and email with highlighted signals, look-alike domain detection, recommended actions, limitations; optional OCR when Tesseract is installed
- CyberAid grounded in approved guides, recovery steps, categories, intelligence and knowledge sources, with numbered source links and an urgent-help banner
- Recovery center: Facebook, Instagram, Gmail, MFS, impersonation, threats; situation-specific checklists; official links only

## Phase 6: Production readiness · Partly done

Done: prod settings (HSTS, secure cookies, SSL redirect, proxy headers), nginx security headers and CSP, Docker Compose stack, structured logging, throttling, permission tests, backup/restore runbook (see DEPLOYMENT.md).

**Remaining before a public launch (honest list):**

1. **Legal review.** Privacy policy, terms and guidelines are drafts and must be reviewed by Bangladeshi counsel.
2. **Credentials.** `ANTHROPIC_API_KEY`, `YOUTUBE_API_KEY`, SMTP, S3 buckets and ClamAV must be configured and tested in the target environment.
3. **Publisher permissions.** Direct publisher feeds are seeded **disabled** until reuse permission is confirmed source by source. The active sources are Google News RSS search feeds.
4. **CAPTCHA.** A honeypot plus rate limits are in place; add hCaptcha/Turnstile on registration and guest reports before broad launch.
5. **Automatic image redaction** (faces, numbers inside screenshots) is not implemented. Moderators review media manually, and media stays private until approved.
6. **Video duration limits** need `ffprobe` (included in the backend Docker image); without it only the size limit applies.
7. **Load testing, error monitoring** (e.g. Sentry) and **frontend automated tests** (Playwright) are not yet set up.
8. **Data retention job** (scheduled deletion of old evidence) needs a policy decision before it is scheduled.
9. **Bangla UI localisation** is not included; the UI is English, and Bangla submissions are supported throughout.

## Suggested next steps

1. Pilot with a small trusted group and a trained moderator team; refine the taxonomy from real reports.
2. Add CAPTCHA, Sentry and Playwright end-to-end tests.
3. Confirm publisher permissions and enable direct feeds one by one.
4. Add an image-redaction helper in the moderation panel.
