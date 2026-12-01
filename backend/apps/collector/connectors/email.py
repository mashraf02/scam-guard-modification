"""Authorised email newsletters → items.

Subscribe a dedicated mailbox (e.g. alerts@yourdomain) to newsletters you are allowed to receive: bank and MFS
security advisories, BGD e-GOV CIRT mailings, Google Alerts by email, publisher newsletters. This connector reads
that mailbox over IMAP (TLS), accepts mail ONLY from allowlisted senders whose message passed DMARC (or SPF + DKIM),
and turns each article link in the newsletter into an item. Tracking redirects are unwrapped; unsubscribe, social
and mailto links are ignored. Nothing is ever sent from the mailbox.
"""
import email
import imaplib
import re
from email.header import decode_header, make_header
from email.utils import parseaddr, parsedate_to_datetime
from html import unescape
from urllib.parse import parse_qs, urlparse

from .base import BaseConnector, ConnectorError, NotConfigured, RawItem

SKIP = re.compile(r"unsubscribe|preferences|manage.?subscription|privacy|facebook\.com/sharer|twitter\.com/intent|"
                  r"linkedin\.com/share|mailto:|view.?in.?browser|/subscribe|list-manage\.com/(?:profile|unsubscribe)", re.I)
ANCHOR = re.compile(r'<a\s[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', re.I | re.S)


def _h(v) -> str:
    try:
        return str(make_header(decode_header(v or "")))
    except Exception:
        return v or ""


def unwrap(url: str) -> str:
    """Google Alerts and common trackers wrap the real link in a query parameter."""
    p = urlparse(url)
    q = parse_qs(p.query)
    for k in ("url", "u", "q", "target", "redirect"):
        if k in q and q[k][0].startswith("http"):
            return q[k][0]
    return url


def authenticated(msg, sender_domain: str) -> bool:
    ar = " ".join(msg.get_all("Authentication-Results", []) or []).lower()
    if not ar:
        return False
    if "dmarc=pass" in ar:
        return True
    return "spf=pass" in ar and "dkim=pass" in ar and sender_domain in ar


def links_from(msg) -> list[tuple[str, str]]:
    html, text = "", ""
    for part in msg.walk() if msg.is_multipart() else [msg]:
        ctype = part.get_content_type()
        if part.get_content_disposition() == "attachment":
            continue
        try:
            body = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "replace")
        except Exception:
            continue
        if ctype == "text/html":
            html += body
        elif ctype == "text/plain":
            text += body
    out, seen = [], set()
    if html:
        for href, inner in ANCHOR.findall(html):
            label = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", inner))).strip()
            url = unwrap(unescape(href.strip()))
            if url.startswith("http") and not SKIP.search(url) and not SKIP.search(label) and len(label) >= 20 and url not in seen:
                seen.add(url)
                out.append((url, label))
    else:
        lines = [l.strip() for l in text.splitlines()]
        for i, line in enumerate(lines):
            for url in re.findall(r"https?://\S+", line):
                url = unwrap(url.rstrip(").,>"))
                title = line.replace(url, "").strip(" -:|") or (lines[i - 1] if i else "")
                if not SKIP.search(url) and len(title) >= 20 and url not in seen:
                    seen.add(url)
                    out.append((url, title))
    return out


class EmailNewsletterConnector(BaseConnector):
    key, label = "email_newsletter", "Email newsletters (IMAP, allowlisted senders)"
    source_type = "news"
    required_credentials = ["NEWSLETTER_IMAP_HOST", "NEWSLETTER_IMAP_USER", "NEWSLETTER_IMAP_PASSWORD"]
    access_notes = ("A dedicated mailbox subscribed to newsletters you're authorised to receive. "
                    "Gmail/Workspace: enable IMAP and use an app password.")
    config_help = '{"folder": "INBOX", "allowed_senders": ["alerts@cirt.gov.bd", "googlealerts-noreply@google.com"], "require_auth": true, "max_messages": 50}'

    def fetch(self):
        allowed = {s.lower() for s in self.config.get("allowed_senders", [])}
        if not allowed:
            raise NotConfigured("Add allowed_senders to the connector config. Mail from anyone else is ignored.")
        host = self.credential("NEWSLETTER_IMAP_HOST")
        try:
            box = imaplib.IMAP4_SSL(host, int(self.config.get("port", 993)), timeout=30)
            box.login(self.credential("NEWSLETTER_IMAP_USER"), self.credential("NEWSLETTER_IMAP_PASSWORD"))
        except imaplib.IMAP4.error as exc:
            raise NotConfigured(f"IMAP login failed: {exc}")
        except OSError as exc:
            raise ConnectorError(f"IMAP connection failed: {exc}")
        try:
            box.select(self.config.get("folder", "INBOX"), readonly=False)
            last = int(self.config.get("_last_uid", 0))
            typ, data = box.uid("search", None, f"UID {last + 1}:*")
            uids = [int(u) for u in (data[0] or b"").split() if int(u) > last][: int(self.config.get("max_messages", 50))]
            for uid in uids:
                self.requests += 1
                typ, msgdata = box.uid("fetch", str(uid), "(RFC822)")
                self.config["_last_uid"] = uid
                if not msgdata or not msgdata[0]:
                    continue
                msg = email.message_from_bytes(msgdata[0][1])
                name, addr = parseaddr(_h(msg.get("From")))
                addr = addr.lower()
                domain = addr.split("@")[-1]
                if addr not in allowed and f"@{domain}" not in allowed:
                    continue
                if self.config.get("require_auth", True) and not authenticated(msg, domain):
                    continue  # spoofed or unauthenticated mail is ignored
                try:
                    when = parsedate_to_datetime(msg.get("Date"))
                except Exception:
                    when = None
                for url, title in links_from(msg)[:25]:
                    yield RawItem(title=title[:300], url=url, published_at=when, author=name or domain,
                                  extra={"newsletter": _h(msg.get("Subject"))[:200], "sender": addr})
            self.connector.config = self.config
        finally:
            try:
                box.logout()
            except Exception:
                pass
