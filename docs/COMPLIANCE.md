# Collection compliance

ScamGuard collects scam intelligence **without relying on paid or approval-gated APIs wherever the law and the
source allow it**, and declines to collect where they don't. This page is the rulebook; the code that enforces it
is `backend/apps/collector/webpolicy.py`.

## What we never do

- Log in as anyone, use someone else's session, or read anything behind a login.
- Solve or bypass CAPTCHAs, anti-bot checks, paywalls, IP blocks or rate limits.
- Scrape platforms whose terms forbid automated collection or that sit behind logins: Facebook, Instagram,
  Threads, TikTok, X/Twitter, LinkedIn, Quora, WhatsApp, Telegram web, Snapchat, Pinterest, YouTube and Google
  pages. These hosts are hard-blocked in `webpolicy.NO_SCRAPE`; only their **official** APIs or oEmbed endpoints
  are used.
- Store full article text. Only the title, the publisher's own meta/feed description (≤ 400–600 characters),
  dates, image URL and the link are kept; the reader is always sent to the original.
- Publish a user's allegation without a moderator's review, or publish personal data (phone numbers, emails and
  account numbers are redacted automatically; moderators check names of private people).
- Show demo or test data as real. Integrations without access say **Pending configuration** or
  **No supported API** and produce nothing.

## How direct web collection works

| Rule | Enforcement |
|---|---|
| robots.txt | Fetched per host, cached 12 h, obeyed for every page and feed. A 401/403 on robots.txt means "disallow all". Unreachable robots.txt = allowed (RFC 9309). |
| Crawl-delay / politeness | `Crawl-delay` is honoured; otherwise ≥ 5 s between requests to one host, coordinated across all Celery workers through Redis. If a host's turn doesn't come within 30 s the request is skipped, never forced. |
| Identification | Every request sends `ScamGuardBot/1.0 (+public-interest scam awareness; …)`. |
| Size | At most 2 MB is read from any page. |
| Scope | Publisher sites are read through their own RSS/Atom feed or Google News sitemap. Article pages are opened only for likely scam stories (classifier relevance ≥ 0.3), at most 10 per run, and only their `<meta>` tags are used. |
| Redirects | A redirect to a blocked platform aborts the request. |
| 429 | `Retry-After` is honoured; the connector waits until then. |

## Source by source

| Source type | Method | Why it's allowed |
|---|---|---|
| Bangladeshi newspapers & TV websites | Publisher RSS/Atom (autodiscovered) or news sitemap, + Google News RSS | Feeds and sitemaps are published for syndication and discovery; robots.txt respected |
| GDELT, Google News RSS, Reddit RSS | Public feeds/APIs, rate-limited | Offered by the providers for this use |
| BGD e-GOV CIRT | Public listing pages | Government advisories intended for public dissemination; robots.txt respected |
| OpenPhish, Phishing.Database, PhishStats | Public feeds within their published limits (PhishStats: 50 requests/day anonymous; we use 4) | Community threat-intel feeds |
| URLhaus, ThreatFox, PhishTank, VirusTotal, Safe Browsing | Official APIs with free keys | Terms accepted when the key is created |
| YouTube | Public channel Atom feeds; embeds via `youtube-nocookie.com`; optional Data API | Official feed and embed mechanisms |
| Facebook official Pages | Facebook Page Plugin, loaded by the visitor's browser; nothing stored | Meta's own embed tool for any public Page |
| Your own Facebook Page | Graph API with your Page token, capped per day | You administer the Page |
| Facebook, Instagram, Threads, X, TikTok, Telegram | Official APIs only, after app review/approval | Pending until you hold the access |
| Mastodon | Public hashtag timelines via the official API, public posts only | Public by the poster's choice; API documented for this |
| Bluesky | Official AT Protocol search with your app password | Official API |
| Email newsletters | IMAP on **your own** mailbox, allowlisted senders, DMARC (or SPF+DKIM) must pass | You subscribed and are authorised to receive them |
| Public link submissions | User-provided URL; preview via official oEmbed (YouTube, TikTok, X, Reddit keyless; Facebook/Instagram with a Meta token) or the site's meta tags if robots.txt allows | The submitter shares a public link; nothing is fetched from login-walled platforms |
| Facebook Groups, WhatsApp groups, LinkedIn, Quora | **Not collected** | No supported access method |

## Publishing

- **Rule A:** established outlets and official bodies are published automatically, attributed, with the
  original link.
- **Rule B:** community/social sources are published only above a high confidence threshold, labelled
  *AI detected · under review*.
- **Rule C:** public submissions are **always** held until a moderator approves them. They're then labelled
  *Community report · reviewed* and stay *unverified*.
- **Rule D:** *Verified* requires a moderator to attach evidence.
- Takedown requests: `/takedown` (public form). Moderators can remove any item, and every action is audit-logged.

## Your responsibilities as the operator

- Read and follow each provider's terms when you create keys (Meta, X, TikTok, abuse.ch, VirusTotal, PhishStats).
- Only connect mailboxes and Telegram channels you're authorised to read.
- If a publisher asks you to stop collecting from their site, disable its connector in Control Room → Sources.
- This is a technical summary, not legal advice. Check Bangladesh's Cyber Security Ordinance and copyright law
  with a lawyer before commercial use.
