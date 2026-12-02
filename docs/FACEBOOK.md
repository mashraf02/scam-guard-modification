# Facebook in ScamGuard: what works, and how

ScamGuard never scrapes Facebook. Everything below uses a method Meta provides for this purpose.

| What | How | Needs | Status |
|---|---|---|---|
| Show official Pages' latest posts (Bangladesh Police PCSW, BGD e-GOV CIRT, bKash…) | Facebook **Page Plugin** (an iframe Facebook serves to the visitor). Admin list: Control Room → Sources → Facebook | Nothing | Works out of the box |
| Share ScamGuard's top alerts to **your own** Facebook Page | Graph API `POST /{page-id}/feed`, hourly, max `META_PAGE_MAX_POSTS_PER_DAY` (default 6), only high-confidence alerts from established/official sources or verified ones, never demo data | `META_PAGE_ID`, `META_PAGE_ACCESS_TOKEN` (Page token with `pages_manage_posts` for a Page you admin; works with the app in development mode, no review) | Off until set |
| Preview Facebook/Instagram links people submit | Meta oEmbed Read | `META_OEMBED_TOKEN` (app token, oEmbed Read feature) | Off until set; moderators open the link by hand otherwise |
| Read posts from other public Pages | Graph API with Page Public Content Access | Meta App Review | `meta_pages` connector, pending until approved |
| Facebook Groups | No API since April 2024 | — | Not possible |

## Getting a Page token for your own Page (about 10 minutes)

1. Create a Facebook Page for ScamGuard (or use the one you run).
2. At developers.facebook.com create an app (type *Business*). You're its admin, so development mode is fine.
3. Graph API Explorer → choose the app → *Get Page Access Token* → tick `pages_manage_posts`, `pages_read_engagement` → choose your Page.
4. Exchange it for a long-lived token (Access Token Tool → *Extend*), then call `GET /me/accounts` with it to get a non-expiring Page token and the Page ID.
5. Put both in `.env`, then run `python manage.py check_keys`. Shares appear in Control Room → Sources → Facebook.

Official pages shown on the site are only displayed by Facebook in the visitor's browser; ScamGuard stores nothing from them.
If a visitor's browser blocks Facebook content, the card shows an "Open" link instead.
