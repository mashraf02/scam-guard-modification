# Sources, connectors and publishing rules

ScamGuard collects only **public** content through **official or public access methods**. It does not log in as
anyone, bypass CAPTCHAs or rate limits, or read private groups, accounts or messages. When a platform has no
supported method, the connector exists but is marked **No supported API** and never runs.

Run `python manage.py seed_sources` to create everything below (82 connectors). Legal and technical limits: [COMPLIANCE.md](COMPLIANCE.md). It is idempotent: it never overwrites an admin's
config, interval or enabled flag.

## How a run works

```
Celery Beat (every minute) → dispatch_due_connectors → run_connector_task(id)   one task per connector
  fetch (connector)            HTTP with timeouts, a ScamGuard user agent and Retry-After on 429
  clean title / extract text
  de-duplicate                 same URL → same video id → same canonical URL → same title fingerprint
                               → near-duplicate title (4-gram Jaccard ≥ 0.72, last 4 days); other sources are
                               recorded as "also reported by"
  classify                     local model: relevance (is it about a scam?) + category, Bangla/English/Banglish
  drop irrelevant              relevance < "discard below" (default 0.35)
  extract attributes           platform, target audience, method, amount/risk, warning signs, country, keywords
  summary                      extractive (first sentences of the source's own description) or LLM if configured
  publish                      rules A/B below; everything else is held for review
  log                          MonitoringTask row: fetched / irrelevant / duplicates / saved / published / held
```

Each connector's `next_run_at` lives in the database, so monitoring resumes after a restart. A cache lock stops two
runs of the same connector overlapping. Failures back off (2, 4, 6 min retries, then exponential up to 24 h);
after `CONNECTOR_ALERT_AFTER_FAILURES` (default 3) failures in a row the connector turns **Error** and every admin
gets a notification. The first success resets everything.

## Publishing rules

| Rule | When | Label shown |
|---|---|---|
| **A** | Connector trust tier is *official* or *established* and relevance ≥ 0.55 | Reported by source |
| **B** | Any other source and relevance ≥ 0.75 | AI detected · under review |
| **C** | Reports submitted on ScamGuard | Stay private until a moderator acts (unchanged from v3) |
| **D** | A moderator attaches evidence with **Verify** | Verified |
| Held | Below the thresholds, not Bangladesh-related (when "Bangladesh only" is on), or auto-publish is off | Not public |

Thresholds live in **Control Room → Classifier & rules**. Every public item links to its original source.
Summaries are never invented: without an LLM they are the source's own first sentences, and if the source gave no
description the summary is left empty.

## Keyless sources (work out of the box)

| Source | Connector | How |
|---|---|---|
| Prothom Alo, The Daily Star, Dhaka Tribune, bdnews24, The Business Standard, Bangla Tribune, Jago News 24, Dhaka Post, RisingBD, New Age | `google_news` | Google News RSS search `site:<domain>` + Bangla/English scam terms |
| Somoy TV, Jamuna TV, Channel 24, Ekattor TV, NTV, RTV, DBC News, Independent TV, ATN News (websites) | `google_news` | Same as above |
| YouTube: Somoy TV, Jamuna TV, Channel 24, NTV News, Independent TV, bdnews24, TBS | `youtube_rss` | Public channel Atom feeds (latest ~15 uploads). Videos are classified; scam-related ones play on the site via `youtube-nocookie.com` |
| YouTube: Ekattor, RTV, DBC, ATN | `youtube_rss` | Pending: paste the channel's @handle in Control Room → Sources → settings and press Add |
| Google News (general Bangla + English queries) | `google_news` | Trust: community (rule B) |
| GDELT DOC 2.0 (BD outlets in English; Bangla-language outlets) | `gdelt` | Keyless; keep ≥ 5 s between requests |
| Reddit r/bangladesh, r/dhaka | `reddit_rss` | Public search RSS |
| BGD e-GOV CIRT alerts and advisories | `html_listing` | Reads the public listing pages (no RSS exists); checks robots.txt; trust: official |
| OpenPhish community feed | `openphish` | Only Bangladesh-related URLs are kept (`.bd`, bKash, Nagad, Rocket, banks, telcos…) |

## Added in v5 (keyless)

| Source | Connector | How |
|---|---|---|
| Every newspaper and TV site above, directly | `news_site` | Finds the publisher's own RSS/Atom feed (`<link rel="alternate">`, then common paths) or its Google News sitemap (robots.txt `Sitemap:` lines). Likely scam stories are enriched with the page's own `og:description`. If neither exists or robots.txt forbids it, the connector says so and Google News keeps covering the site. |
| Phishing.Database | `phishing_database` | Public GitHub list of active phishing links, Bangladesh-related only |
| PhishStats | `phishstats` | Public API, 4 requests/day (limit is 50 anonymous) |
| Mastodon | `mastodon_tag` | Public hashtag timelines (`#bkash #nagad #bangladesh #scamalert` on mastodon.social, editable) |
| Any public threat list | `url_list` | Add a plain-text or CSV list of URLs/domains in the Control Room |
| Google Alerts | `rss` or `email_newsletter` | Create alerts at google.com/alerts for "প্রতারণা", "bkash scam"… and either choose *Deliver to: RSS feed* and paste the feed URL into an `rss` connector, or deliver to the newsletter mailbox |

## Public link submissions

`/submit-link` lets anyone report a Facebook, Instagram, TikTok, YouTube, X, Telegram, Threads, Reddit or website
link. The submission is stored with its original URL, platform and the submitter's description, then a Celery
task fetches a preview **only through official oEmbed** (YouTube, TikTok, X and Reddit need no key; Facebook and
Instagram need `META_OEMBED_TOKEN`), classifies it in Bangla/English, and scores website links for warning signs.
It always stays under review (rule C). Repeat submissions of the same link increase a counter so moderators see the
most-reported first. Approved items are published as *Community report · reviewed*; approved websites are added to
Suspicious Websites.

## Authorised email newsletters

`email_newsletter` reads a dedicated mailbox over IMAP (`NEWSLETTER_IMAP_*`). Mail is used only if the sender is in
the connector's `allowed_senders` (address or `@domain`) **and** passed DMARC (or SPF + DKIM). Article links are
taken from the newsletter (tracking redirects unwrapped, unsubscribe/social links dropped). Two connectors are
seeded: *official advisories* (trust: official; add your bank/MFS/CIRT senders) and *Google Alerts & publishers*
(trust: community, folder `Alerts`).

## Sources that need a key or approval

| Source | Connector | What you need | Cost |
|---|---|---|---|
| YouTube keyword search | `youtube_api` | `YOUTUBE_API_KEY` (Google Cloud → YouTube Data API v3) | Free, 10,000 units/day (a search costs 100) |
| URLhaus | `urlhaus` | `URLHAUS_AUTH_KEY` from auth.abuse.ch (required since June 2025) | Free |
| Google Safe Browsing | lookup for **Check a URL** | `GOOGLE_SAFE_BROWSING_KEY` | Free (non-commercial) |
| VirusTotal | lookup for **Check a URL** | `VIRUSTOTAL_API_KEY` | Free public API, 4/min, 500/day |
| PhishTank | `phishtank` | `PHISHTANK_APP_KEY` | Free (registration sometimes paused) |
| Facebook Pages | `meta_pages` | `META_ACCESS_TOKEN` with Page Public Content Access (Meta app review), Page IDs in config | Free, review required |
| Instagram | `instagram_business` | `META_ACCESS_TOKEN`, your IG professional account ID, usernames of public business accounts | Free, review required |
| Threads | `threads_api` | `THREADS_ACCESS_TOKEN` with keyword search permission | Free, review required |
| X (Twitter) | `x_api` | `X_BEARER_TOKEN` on a paid tier | Paid |
| TikTok | `tiktok_research` | `TIKTOK_CLIENT_KEY/SECRET` from the Research API | Approved researchers only |
| Telegram | `telegram_bot` | `TELEGRAM_BOT_TOKEN`; the bot must be an **admin** of each channel; list them in `allowed_channels` | Free |
| Reddit (higher volume) | `reddit_api` | `REDDIT_CLIENT_ID/SECRET` (script app) | Free, non-commercial |
| ThreatFox | `threatfox` | Same `URLHAUS_AUTH_KEY` (abuse.ch) | Free |
| Bluesky | `bluesky_search` | `BLUESKY_HANDLE` + `BLUESKY_APP_PASSWORD` | Free |
| Email newsletters | `email_newsletter` | `NEWSLETTER_IMAP_HOST/USER/PASSWORD` + `allowed_senders` | Free |
| Facebook/Instagram link previews | submissions | `META_OEMBED_TOKEN` (Meta app with oEmbed Read) | Free, app review |

Keys go in `.env` **or** Control Room → Sources → API credentials (encrypted with `CREDENTIALS_ENCRYPTION_KEY`).
Environment variables always win. Setting a key moves waiting connectors back to *active* immediately.

## No supported access method

| Platform | Why | What to do instead |
|---|---|---|
| Facebook Groups | Meta retired the Groups API in April 2024 | Ask group admins to forward warnings to your report form |
| WhatsApp groups | Private by design | Run a WhatsApp Business tip line that links to the report form |
| LinkedIn | No public post-search API | — |
| Quora | No public API; crawling not permitted | — |
| ScamCheck Bangladesh | No public feed found | Add a feed URL in the connector's config when one exists |

## Adding a source

Control Room → Sources: any RSS/Atom feed (`rss`), a Google News domain (`google_news`), a YouTube channel
(`youtube_rss`) or an official listing page (`html_listing`) can be added without code. New connector types are a
class in `apps/collector/connectors/` with `fetch()` yielding `RawItem`/`RawURL`, registered in `REGISTRY`.
