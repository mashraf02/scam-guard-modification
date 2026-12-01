"""Reference content safe for production: taxonomy, guides, recovery links, sources, layout and default theme.

Contains no reports, users or statistics. Demo content lives in `seed_demo` (development only).
"""
from urllib.parse import quote

from django.core.management.base import BaseCommand

from apps.awareness.models import AwarenessArticle
from apps.integrations.models import SocialSource
from apps.integrations.services import sync_jobs
from apps.intelligence.models import ScamCategory
from apps.news.models import NewsSource
from apps.recovery.models import RecoveryGuide, RecoveryStep
from apps.site_config.models import DEFAULT_TOKENS, SiteSettings, ThemeConfiguration
from apps.site_config.views import ensure_sections

C = [
    # slug, name, icon, color, short, tactics, warning_signs, prevention, keywords
    ("mfs-fraud", "bKash, Nagad and Rocket fraud", "smartphone", "#E2136E",
     "Fake support calls, refund tricks and OTP theft on mobile financial services.",
     ["A caller claims to be from bKash, Nagad or Rocket support", "They say your account will be blocked or a bonus is waiting",
      "A code arrives by SMS and they ask you to read it out", "With the code or PIN they move your balance"],
     ["Anyone asking for your OTP or PIN", "\"Money was sent by mistake, please return it\"", "Calls from personal numbers claiming to be official"],
     ["Never share an OTP or PIN, even with someone who sounds official", "Check balances only in the official app",
      "Call the helpline yourself: bKash 16247, Nagad 16167", "If money left your account, call the helpline immediately"],
     ["বিকাশ", "নগদ", "রকেট", "bkash", "nagad", "rocket", "mfs", "mobile banking", "মোবাইল ব্যাংকিং", "ক্যাশ আউট", "এজেন্ট", "ভুল করে"]),
    ("otp-pin-fraud", "OTP and PIN fraud", "key-round", "#F59F00",
     "Tricks to get the one-time code or PIN that unlocks your money or accounts.",
     ["A pretext call, SMS or message creates a reason for a code", "They trigger a login or reset so a real code is sent to you",
      "They pressure you to share it quickly"],
     ["A code you didn't request", "Someone asking you to read a code back", "Time pressure"],
     ["Treat every OTP as a key to your money", "Read the SMS text: it usually says never share", "Hang up and call the official number"],
     ["otp", "ওটিপি", "pin", "পিন", "verification code", "কোড"]),
    ("facebook-hacking", "Facebook account hacking", "user-x", "#1877F2",
     "Phishing pages and fake security warnings used to take over Facebook accounts.",
     ["A message says your page or profile will be disabled", "The link opens a fake Facebook login", "They change your email and phone",
      "Friends receive urgent money requests from your account"],
     ["Messages from 'Meta Support' in Messenger", "Login pages outside facebook.com", "Requests for your 2FA code"],
     ["Turn on two-factor authentication with an authenticator app", "Only log in at facebook.com", "Use facebook.com/hacked if you lose access"],
     ["ফেসবুক", "facebook", "আইডি হ্যাক", "hacked", "হ্যাক", "page", "পেজ", "messenger", "মেসেঞ্জার", "meta"]),
    ("impersonation", "Impersonation and fake profiles", "copy", "#4C6EF5",
     "Cloned profiles of friends, officials or brands used to ask for money or data.",
     ["A copy of a real profile sends friend requests", "They message the person's contacts with an emergency",
      "They ask for money through MFS"],
     ["A second account of someone you're already friends with", "Unusual tone or urgency", "Payment to a new number"],
     ["Call the person on a number you know", "Report the fake profile to the platform", "Warn your contacts"],
     ["impersonat", "fake profile", "ভুয়া আইডি", "ছদ্মবেশ", "clone"]),
    ("phishing", "Phishing and fake links", "link-2", "#E8590C",
     "Look-alike websites and links that steal passwords, cards and codes.",
     ["A message with an urgent link", "The site copies a real brand's design", "Whatever you type goes to the scammer"],
     ["Misspelled or odd domains", "Shortened links", "Requests to 'verify' your account"],
     ["Type the website address yourself", "Check the exact domain before logging in", "Use a password manager"],
     ["phishing", "link", "লিংক", "fake website", "ভুয়া ওয়েবসাইট", "verify"]),
    ("online-shopping", "Fake online shops", "shopping-bag", "#0CA678",
     "Facebook pages and sites that take advance payment and never deliver.",
     ["Products advertised far below market price", "Advance payment or 'delivery charge' by MFS", "Blocked after payment"],
     ["Very new pages with copied photos", "Refusal of cash on delivery", "Pressure to pay now"],
     ["Prefer cash on delivery", "Check page age and real reviews", "Keep payment proof and chats"],
     ["অনলাইন শপ", "অর্ডার", "ডেলিভারি", "অগ্রিম", "ই-কমার্স", "online shop", "e-commerce", "পণ্য", "delivery"]),
    ("job-recruitment", "Job and recruitment fraud", "briefcase", "#F08C00",
     "Fake recruiters charging registration, training or visa fees.",
     ["Attractive local or overseas job offer", "Registration, medical or processing fee requested",
      "Fake offer letters or visa copies", "Contact stops after payment"],
     ["Payment before hiring", "No proper interview", "Payment to a personal number"],
     ["Verify licensed recruiting agencies", "Check visas on the embassy's official site", "Real employers rarely charge applicants"],
     ["চাকরি", "নিয়োগ", "ভিসা", "বিদেশ", "job", "visa", "recruitment", "মালয়েশিয়া", "সৌদি", "দুবাই"]),
    ("investment", "Investment and Ponzi schemes", "trending-up", "#2F9E44",
     "Guaranteed-return schemes, fake trading apps and MLM chains.",
     ["Promise of high or doubled returns", "Small early payouts build trust", "Withdrawals blocked after big deposits"],
     ["Guaranteed profit", "Commission for recruiting others", "Unlicensed apps or groups"],
     ["Check BSEC or Bangladesh Bank approval", "Be wary of guaranteed returns", "Report immediately if withdrawals stop"],
     ["বিনিয়োগ", "দ্বিগুণ", "ক্রিপ্টো", "এমএলএম", "investment", "crypto", "forex", "mlm", "ponzi", "ট্রেডিং"]),
    ("fake-loan", "Fake loan and charity scams", "hand-coins", "#7950F2",
     "Instant-loan apps with hidden fees and fake donation drives.",
     ["Easy loan offers without checks", "Processing fee before the loan", "Fake charity appeals after disasters"],
     ["Fees before disbursement", "Apps asking for contact list access", "Unverifiable charities"],
     ["Borrow only from licensed institutions", "Donate through known organisations", "Never pay to receive a loan"],
     ["loan", "লোন", "ঋণ", "charity", "দান", "donation", "অনুদান"]),
    ("blackmail-extortion", "Threats, blackmail and extortion", "siren", "#C92A2A",
     "Threats to leak images, fake police calls and coercive money demands.",
     ["Private images or information are obtained or faked", "\"Pay or it goes viral\" or \"pay or we file a case\"",
      "Each payment leads to a bigger demand"],
     ["Threats to share private photos", "Callers posing as police asking for money", "Demands for secrecy"],
     ["Don't pay", "Keep evidence: screenshots, numbers, links", "Call 999 or go to your police station", "Tell someone you trust"],
     ["হুমকি", "ব্ল্যাকমেইল", "blackmail", "ভাইরাল", "ফাঁস", "চাঁদা", "extortion", "sextortion", "threat"]),
    ("street-molom-party", "Molom Party and street fraud", "bus", "#5F3DC4",
     "Gangs on transport and streets who drug, blind or distract victims to rob them.",
     ["A friendly stranger on a bus, launch or train", "Offers tea, coconut water or snacks, or smears balm on the eyes",
      "Robs the victim once they are unconscious or blinded"],
     ["Strangers offering food or drink", "Over-friendly fellow passengers", "Being touched in a crowd"],
     ["Don't accept food or drink from strangers", "Share your live location on long trips", "Call 999 in danger"],
     ["মলম পার্টি", "অজ্ঞান পার্টি", "অজ্ঞান", "মলম", "বাসে", "যাত্রী", "molom", "ojnan"]),
    ("identity-theft", "Identity theft", "fingerprint", "#495057",
     "Misuse of NID, photos and personal details to open accounts or take loans.",
     ["Copies of NID or photos are collected", "SIMs, MFS accounts or loans are opened in your name"],
     ["Unknown SIMs registered to your NID", "Messages about accounts you didn't open"],
     ["Share NID copies only when required and mark them for purpose", "Check SIMs registered to your NID with your operator",
      "Report misuse quickly"],
     ["identity", "nid", "এনআইডি", "জাতীয় পরিচয়পত্র", "পরিচয়"]),
    ("sim-fraud", "SIM-related fraud", "signal", "#1098AD",
     "SIM swaps and SIMs registered with stolen identities to intercept codes.",
     ["Your SIM stops working unexpectedly", "Codes for your accounts go to the scammer's SIM"],
     ["Sudden loss of network", "Account alerts you didn't trigger"],
     ["Contact your operator immediately if your SIM stops", "Use app-based authentication where possible"],
     ["sim", "সিম", "sim swap", "রেজিস্ট্রেশন"]),
    ("ai-voice-deepfake", "AI voice and deepfake scams", "audio-waveform", "#AE3EC9",
     "Cloned voices or fake videos of relatives or public figures asking for money.",
     ["A call that sounds like a relative in trouble", "A video of a celebrity promoting an investment"],
     ["Urgency plus secrecy", "Requests for unusual payment methods"],
     ["Agree a family code word", "Call back on a known number", "Be sceptical of celebrity investment videos"],
     ["deepfake", "ডিপফেক", "voice clone", "ai voice", "কণ্ঠ"]),
    ("romance", "Romance scams", "heart-crack", "#D6336C",
     "Online relationships built to request money, gifts or visa fees.",
     ["A fast-moving online relationship", "A sudden emergency or customs fee", "Requests for money transfers"],
     ["Refusing video calls", "Stories that keep changing", "Money requests from someone you've never met"],
     ["Never send money to someone you haven't met", "Reverse-search profile photos", "Talk to a friend before paying"],
     ["romance", "প্রেম", "relationship", "gift", "পার্সেল"]),
    ("lottery-prize", "Lottery and prize scams", "gift", "#FD7E14",
     "\"You won\" messages that require a fee or code to claim the prize.",
     ["SMS or call announcing a prize", "A 'tax' or 'delivery fee' is required", "They disappear after payment"],
     ["A draw you never entered", "Fees before a prize", "Gift parcels from abroad"],
     ["You can't win a draw you didn't enter", "Never pay to receive a prize", "Report the number"],
     ["লটারি", "জিতেছেন", "পুরস্কার", "উপহার", "gift", "lottery", "prize", "winner"]),
    ("other-emerging", "Other and emerging scams", "radar", "#868E96",
     "New patterns not covered by other categories yet.",
     [], [], ["Report anything new so others can be warned"], []),
]

GUIDES = [
    ("never-share-otp", "Why you should never share an OTP", "explainer", "otp-pin-fraud",
     "An OTP is a one-time key. Anyone who has it can act as you.",
     "## What an OTP is\nA one-time password (OTP) is a short code sent to your phone to confirm that **you** are the person "
     "logging in or paying.\n\n## Why scammers want it\nScammers often already know your number. They start a login, reset or "
     "payment, and the real service sends **you** the code. If you read it out, they finish the action.\n\n## What to do\n- No "
     "real support agent will ask for your OTP.\n- If someone asks, hang up.\n- If you already shared it, call your provider's "
     "official helpline immediately (bKash 16247, Nagad 16167)."),
    ("check-a-link", "How to check a link before you click", "checklist", "phishing",
     "Five quick checks that stop most phishing pages.",
     "1. **Read the domain right before the first single slash.** `bkash.com.secure-login.xyz` is not bKash.\n"
     "2. **Be wary of shortened links** such as bit.ly. They hide the destination.\n"
     "3. **Look for urgency.** \"Verify within 24 hours\" is a pressure tactic.\n"
     "4. **Type the address yourself** instead of tapping the link.\n"
     "5. **Never enter a password or code** on a page you reached from a message."),
    ("after-mfs-fraud", "What to do in the first hour after MFS fraud", "guide", "mfs-fraud",
     "Speed matters. These steps give you the best chance of stopping further loss.",
     "## Right now\n- Call the provider's official helpline: **bKash 16247**, **Nagad 16167**, Rocket **16216**.\n"
     "- Give the transaction ID, time and amount.\n- Change your PIN from the official app.\n\n## Today\n- Keep screenshots of "
     "messages, numbers and transaction records.\n- File a General Diary (GD) at your police station.\n- Report the incident on "
     "ScamGuard to warn others.\n\n## Be careful\nAnyone who offers to \"get your money back\" for a fee is usually running a "
     "second scam."),
    ("safe-online-shopping", "Shopping safely from Facebook pages", "checklist", "online-shopping",
     "A short checklist before you pay an online seller.",
     "- Prefer **cash on delivery**.\n- Check when the page was created and whether reviews look real.\n- Search the page name "
     "with the word \"scam\" or \"প্রতারণা\".\n- Avoid paying the full amount in advance to a personal number.\n- Keep chats, "
     "payment proof and the page link."),
    ("job-offer-checks", "Is this job offer real?", "guide", "job-recruitment",
     "Questions to ask before you pay anything for a job or visa.",
     "## Ask\n- Is the agency licensed by the government?\n- Did you have a real interview?\n- Is money requested before an "
     "offer?\n\n## Verify\n- Check visas only on the destination country's official embassy website.\n- Ask to pay through a "
     "registered bank account, not a personal MFS number.\n\n## Remember\nGenuine employers rarely charge applicants."),
    ("handling-threats", "If someone threatens or blackmails you", "guide", "blackmail-extortion",
     "Your safety comes first. You are not to blame.",
     "## Stay safe\n- If you're in danger, call **999**.\n- Don't meet or confront the person.\n\n## Don't pay\nPaying rarely "
     "ends the threats; it usually leads to bigger demands.\n\n## Keep evidence\nTake screenshots of messages, profiles and "
     "numbers before blocking.\n\n## Get help\nGo to your police station, or contact Police Cyber Support for Women (PCSW) "
     "through its official Facebook page if you are a woman facing online harassment. Tell someone you trust."),
    ("molom-party-travel", "Travelling safely: avoiding Molom and Ojnan party gangs", "guide", "street-molom-party",
     "Simple habits that protect you on buses, launches and trains.",
     "- Don't accept food, drinks or snacks from strangers.\n- Keep your own sealed water.\n- Share your live location with family "
     "on long trips.\n- Keep cash and phones in inner pockets.\n- If you feel dizzy suddenly, tell the driver, conductor or "
     "nearby passengers and call 999."),
]

RECOVERY = [
    ("facebook-hacked", "facebook", "Facebook account hacked", "Recover a compromised Facebook account through Facebook's own pages.",
     "https://www.facebook.com/hacked", "Open facebook.com/hacked", "user-x",
     [{"key": "still_in", "label": "I can still log in"}, {"key": "pw_changed", "label": "My password was changed"},
      {"key": "all_changed", "label": "My email and phone were changed too"}, {"key": "friends_asked", "label": "Friends are being asked for money"}],
     [("immediate", ["still_in"], "Change your password and log out of devices you don't recognise", "",
       "https://accountscenter.facebook.com/password_and_security", "Open Accounts Center"),
      ("immediate", ["friends_asked"], "Warn friends through another channel not to send money", "", "", ""),
      ("immediate", [], "Check your email for a message from Facebook about changes, and use its undo link", "", "", ""),
      ("recover", ["pw_changed", "all_changed"], "Go to facebook.com/hacked and choose that your account is compromised", "",
       "https://www.facebook.com/hacked", "Open recovery"),
      ("recover", ["pw_changed"], "Or use Find your account with your old email or phone", "",
       "https://www.facebook.com/login/identify", "Find your account"),
      ("recover", ["all_changed"], "Follow the identity confirmation steps on Facebook's own page only", "", "", ""),
      ("recover", [], "Try from a phone and network you have used before", "", "", ""),
      ("after", [], "Turn on two-factor authentication with an authenticator app", "", "", ""),
      ("after", [], "Review apps and websites connected to your account", "", "", "")]),
    ("instagram-hacked", "instagram", "Instagram account hacked", "Use Instagram's official recovery flow.",
     "https://www.instagram.com/hacked/", "Open instagram.com/hacked", "camera",
     [{"key": "locked_out", "label": "I can't log in"}, {"key": "still_in", "label": "I can still log in"}],
     [("immediate", ["still_in"], "Change your password and remove unknown devices", "", "", ""),
      ("recover", ["locked_out"], "Open Instagram's hacked-account page and follow the steps", "",
       "https://www.instagram.com/hacked/", "Open recovery"),
      ("recover", [], "Check your email for a message from security@mail.instagram.com about changes", "", "", ""),
      ("after", [], "Turn on two-factor authentication", "", "", "")]),
    ("gmail-compromised", "gmail", "Gmail or Google account compromised", "Recover your Google account and secure it.",
     "https://accounts.google.com/signin/recovery", "Open Google account recovery", "mail",
     [{"key": "locked_out", "label": "I can't sign in"}, {"key": "still_in", "label": "I can still sign in"}],
     [("recover", ["locked_out"], "Use Google's account recovery page and answer as accurately as you can", "",
       "https://accounts.google.com/signin/recovery", "Recover account"),
      ("immediate", ["still_in"], "Run Google's Security Checkup", "", "https://myaccount.google.com/security-checkup",
       "Security Checkup"),
      ("after", [], "Change passwords on other accounts that used the same password", "", "", ""),
      ("after", [], "Turn on 2-Step Verification", "", "", "")]),
    ("mfs-fraud", "mfs", "Money taken through bKash, Nagad or Rocket", "Stop further transfers and preserve evidence.",
     "https://www.bkash.com/", "bKash official website", "smartphone", [],
     [("immediate", [], "Call the official helpline now: bKash 16247, Nagad 16167, Rocket 16216", "Have the transaction ID ready.", "", ""),
      ("immediate", [], "Change your PIN in the official app", "", "", ""),
      ("recover", [], "Keep screenshots of messages, numbers and transaction records", "", "", ""),
      ("recover", [], "File a General Diary (GD) at your police station", "", "", ""),
      ("after", [], "Ignore anyone who offers to recover your money for a fee", "", "", "")]),
    ("impersonation", "impersonation", "Someone is impersonating me", "Report fake profiles and protect your contacts.",
     "https://www.facebook.com/help/", "Facebook Help Centre", "copy", [],
     [("immediate", [], "Take screenshots of the fake profile and its messages", "", "", ""),
      ("immediate", [], "Warn friends and family not to send money", "", "", ""),
      ("recover", [], "Report the profile from its page: ••• → Report → Pretending to be someone", "", "", ""),
      ("after", [], "Limit who can see your friends list and photos", "", "", "")]),
    ("threats-extortion", "threats", "Threats or extortion", "Personal safety first, then evidence and official help.",
     "https://www.police.gov.bd/", "Bangladesh Police", "siren", [],
     [("immediate", [], "If you're in danger, call 999", "", "", ""),
      ("immediate", [], "Don't pay and don't meet the person", "", "", ""),
      ("recover", [], "Save evidence before blocking: screenshots, numbers, links", "", "", ""),
      ("recover", [], "Report to your police station", "", "", ""),
      ("after", [], "Talk to someone you trust", "", "", "")]),
]


def gnews(q, lang="en"):
    return f"https://news.google.com/rss/search?q={quote(q)}+when:7d&hl={lang}&gl=BD&ceid=BD:{lang}"


NEWS = [
    ("Google News · scam Bangladesh (EN)", gnews("scam Bangladesh"), True),
    ("Google News · fraud Bangladesh (EN)", gnews("fraud Bangladesh"), True),
    ("Google News · প্রতারণা (BN)", gnews("প্রতারণা", "bn"), True),
    ("Google News · মলম পার্টি (BN)", gnews("মলম পার্টি", "bn"), True),
]
PUBLISHERS = ["The Daily Star", "Dhaka Tribune", "Prothom Alo", "bdnews24.com", "Jugantor", "Kaler Kantho", "Ittefaq",
              "Bangla Tribune", "Samakal"]


class Command(BaseCommand):
    help = "Seed reference content (categories, guides, recovery, sources, homepage, theme). Idempotent."

    def handle(self, *args, **opts):
        for i, (slug, name, icon, color, short, tac, warn, prev, kw) in enumerate(C):
            ScamCategory.objects.update_or_create(slug=slug, defaults=dict(
                name=name, icon=icon, color=color, short=short, description=short, tactics=tac, warning_signs=warn,
                prevention=prev, keywords=kw, order=i, is_featured=i < 6))
        for i, (slug, title, kind, cat, summary, body) in enumerate(GUIDES):
            AwarenessArticle.objects.update_or_create(slug=slug, defaults=dict(
                title=title, kind=kind, category=ScamCategory.objects.get(slug=cat), summary=summary, body=body,
                order=i, is_featured=i < 3, reading_minutes=max(2, len(body.split()) // 180 + 1)))
        for i, (slug, prov, title, summary, url, label, icon, situations, steps) in enumerate(RECOVERY):
            g, _ = RecoveryGuide.objects.update_or_create(slug=slug, defaults=dict(
                provider=prov, title=title, summary=summary, official_url=url, official_label=label, icon=icon,
                situations=situations, order=i))
            g.steps.all().delete()
            for j, (phase, sits, text, detail, link, link_label) in enumerate(steps):
                RecoveryStep.objects.create(guide=g, phase=phase, situations=sits, text=text, detail=detail, link=link,
                                            link_label=link_label, order=j)
        for name, url, active in NEWS:
            NewsSource.objects.get_or_create(name=name, defaults=dict(
                rss_url=url, website="https://news.google.com", method="rss", trust_level="medium", is_active=active,
                permission_note="Public Google News RSS search feed; links point to publishers."))
        for name in PUBLISHERS:
            NewsSource.objects.get_or_create(name=name, defaults=dict(
                method="rss", is_active=False, trust_level="high",
                permission_note="Not enabled: confirm a permitted RSS feed or API and reuse terms before activating."))
        SocialSource.objects.get_or_create(platform="facebook_page", name="Example: public awareness Page",
                                           defaults={"url": "https://www.facebook.com/",
                                                     "note": "Requires an approved Meta app and Page permissions."})
        if not ThemeConfiguration.objects.filter(status="published").exists():
            from django.utils import timezone
            ThemeConfiguration.objects.create(name="ScamGuard Wave", tokens=DEFAULT_TOKENS, status="published",
                                              published_at=timezone.now(), note="Default theme")
        ensure_sections()
        s = SiteSettings.load()
        if not s.homepage_published:
            from apps.site_config.models import HomepageSection
            from django.utils import timezone
            s.homepage_published = [x.as_dict() for x in HomepageSection.objects.all()]
            s.homepage_published_at = timezone.now()
            s.save()
        sync_jobs()
        # v4 taxonomy (32 categories), keywords, sources and connectors. Runs last so its names win.
        from django.core.management import call_command

        call_command("seed_sources", verbosity=0)
        if opts.get("verbosity", 1):
            self.stdout.write(self.style.SUCCESS(
                f"Seeded {len(C)} categories, {len(GUIDES)} guides, {len(RECOVERY)} recovery guides, sources, theme and layout."))
