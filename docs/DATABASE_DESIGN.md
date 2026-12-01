# Database design

PostgreSQL in production (SQLite works for local development). Most content tables use UUID primary keys via `core.TimeStampedModel` (`id`, `created_at` indexed, `updated_at`).

## Entity map

```
User 1─* ScamReport *─1 ScamCategory 1─* ScamIntelligence *─? NewsArticle / VideoItem
            │  └─* Evidence (private storage)
            │  └─* ReportStatusHistory
            └─? Incident (many reports → one distinct incident)
User 1─* Post 1─* PostMedia · 1─* Comment (parent → one reply level) · 1─* Reaction · 1─* SavedPost
Post ─? ScamReport (author's own report only)
NewsSource 1─* NewsArticle (duplicate_of → self) · 1─* NewsIngestionRun
YouTubeChannel 1─* VideoItem
AutomationJob 1─* JobExecution
ThemeConfiguration (versioned) · HomepageSection (draft rows) · SiteSettings (singleton + published homepage snapshot)
ModerationAction · AuditLog (append-only) · ContentFlag · TakedownRequest
Notification · Subscription(user, category)
AIAnalysis (redacted excerpt + hash) · Conversation 1─* Message · KnowledgeSource
AwarenessArticle · RecoveryGuide 1─* RecoveryStep · DailySnapshot
```

## Key tables

| Model | Notable fields | Notes |
|---|---|---|
| `accounts.User` | `role`, `email` (unique), `email_verified`, `is_suspended`, profile fields | Superusers are forced to `admin` |
| `intelligence.ScamCategory` | `slug`, `tactics[]`, `warning_signs[]`, `prevention[]`, `keywords[]`, `order`, `is_active`, `merged_into` | Admin can add, rename, reorder, deactivate or merge |
| `reports.ScamReport` | `code` (R-XXXXXXXX), `reporter` (nullable for guests), `guest_email`, `indicator` (private), `consent_publish`, `consent_processing`, `display_anonymous`, `status`, `incident`, `pii_flags`, `public_summary` | Indexes: (`status`, `-created_at`), (`category`, `status`) |
| `reports.Evidence` | `file` (private storage), `sha256` (indexed), `mime`, `size`, `scan_status` | Never exposed by public serializers |
| `reports.Incident` | `code` (SG-YYYY-NNNNN), `status`, `confirmed_loss` | Distinct-incident and confirmed-loss metrics |
| `community.Post` | `kind`, `status`, `is_anonymous`, `sensitive`, `pii_flags`, `helpful_count`, `comment_count`, `published_at` | Index: (`status`, `kind`, `-published_at`) |
| `community.PostMedia` | `file` (private), `public_file` (set on approval), `scan_status` | Quarantine pattern |
| `community.Reaction` / `SavedPost` | unique (`post`, `user`, `kind`) / (`post`, `user`) | DB-level constraints |
| `news.NewsArticle` | `url` (unique), `canonical_url`, `fingerprint`, `duplicate_of`, `review_status`, `ai_summary`, `ai_model`, `ai_generated_at` | Three-way dedupe: URL, canonical URL, title fingerprint (7 days) |
| `video.VideoItem` | `video_id` (unique), `embeddable`, `available`, `last_checked_at`, `review_status` | Availability job keeps flags current |
| `site_config.ThemeConfiguration` | `version` (unique), `status`, `tokens` (validated whitelist), `published_at` | One `published` at a time; rollback = republish archived version |
| `integrations.AutomationJob` | `key`, `kind`, `enabled`, `interval_minutes`, `next_run_at`, `last_status`, `consecutive_failures`, `max_retries`, `meta.quota` | Synced automatically from sources |
| `moderation.AuditLog` | `actor`, `action`, `target_type`, `target_id`, `meta`, `ip`, `at` | Read-only in admin |

## Public vs private

| Data | Public | Reporter | Moderator |
|---|---|---|---|
| Report title/summary | Redacted, only if consented + approved | Full | Full |
| Report description | No (public uses redacted `public_summary`) | Yes | Yes |
| Indicator, guest email | No | Yes / n.a. | Yes |
| Evidence | Never | Signed URL | Signed URL, audit-logged |
| Post body | Redacted on output | Redacted on output | Full + PII flags |
| Unapproved post media | No | Signed URL | Signed URL |
| AI analyzer input | Not stored beyond 500-char redacted excerpt + hash | | |
