import { Link, Navigate, useParams } from "react-router-dom";
import { Markdown } from "@/components/common";
import { useSiteConfig } from "@/services/queries";

const PAGES: Record<string, { title: string; body: (email: string) => string }> = {
  privacy: {
    title: "Privacy policy",
    body: (email) => `ScamGuard collects only what it needs to review scam reports, run the community and publish anonymised statistics.

## What we collect
- **Account details:** username, email and the profile details you choose to add.
- **Reports:** what you write, the category, channel, approximate location and any amount you say you lost.
- **Evidence:** files you upload. These are stored privately and are never published.
- **Indicators:** phone numbers, links or accounts used by a scammer. These stay private unless a moderator verifies and redacts them.
- **Analyzer inputs:** we keep a short, redacted excerpt and the result, not the full message.

## How we use it
- To review and moderate reports and posts.
- To group duplicate reports about the same incident.
- To produce statistics. Location groups smaller than a minimum size are merged so individuals can't be identified.
- To send you status updates and alerts you asked for.

## Who can see it
- Public posts and published report summaries are redacted. Phone numbers, emails and long account numbers are hidden automatically.
- Evidence and private fields are visible only to you and ScamGuard moderators. Every moderator access to evidence is logged.
- We don't sell personal data. If an AI provider is used for analysis, we send redacted text only.

## Your choices
You can edit your profile, keep reports private, post anonymously, and ask us to correct or delete your data by emailing [${email}](mailto:${email}).

## Retention
Evidence and private report data are kept only as long as needed for review, safety and legal obligations, then deleted according to our retention schedule.`,
  },
  terms: {
    title: "Terms of use",
    body: () => `By using ScamGuard you agree to these terms.

## What ScamGuard is
An awareness and community reporting service. It is **not** a bank, the police, a court or a recovery service. It can't recover accounts or money.

## Your content
- Only post things you have the right to share.
- Don't post passwords, PINs, OTPs, national ID numbers or other people's private information.
- Don't accuse a named person or business without evidence. Community reports are labelled as claims until verified.

## Labels
"Verified" means a report was reviewed against ScamGuard's documented checks. It is not a legal finding.

## AI features
The analyzer and CyberAid give automated assessments and guidance. They can be wrong and are not proof of fraud.

## Removal
We may remove content that breaks these terms. You can ask us to remove content about you using the removal request form.`,
  },
  guidelines: {
    title: "Community guidelines",
    body: () => `ScamGuard works when reports are accurate, safe and kind.

- **Describe the method, not the person.** Explain how the scam worked so others can recognise it.
- **Protect privacy.** Blur phone numbers, account numbers, faces and addresses in screenshots.
- **No harassment or revenge.** Don't publish someone's details to shame them.
- **Be supportive.** Many victims feel embarrassed. Comments that blame victims are removed.
- **Report problems.** Use "Report post" if something is harmful, inaccurate or exposes private information.

Moderators may redact, dispute, archive or remove content that breaks these guidelines.`,
  },
};

export default function Legal() {
  const { page = "" } = useParams();
  const { data: site } = useSiteConfig();
  const p = PAGES[page];
  if (!p) return <Navigate to="/legal/privacy" replace />;
  return (
    <article className="mx-auto max-w-2xl px-4 py-10 sm:px-6">
      <nav className="mb-6 flex gap-4 text-[13px] text-muted">
        {Object.entries(PAGES).map(([k, v]) => <Link key={k} to={`/legal/${k}`} className={k === page ? "text-foreground" : "hover:text-foreground"}>{v.title}</Link>)}
      </nav>
      <h1 className="mb-4 text-3xl font-semibold">{p.title}</h1>
      <Markdown>{p.body(site?.contact_email || "hello@scamguard.local")}</Markdown>
      <p className="mt-10 border-t border-border pt-4 text-[12px] text-muted">Draft pending review by qualified counsel under current Bangladesh law.</p>
    </article>
  );
}
