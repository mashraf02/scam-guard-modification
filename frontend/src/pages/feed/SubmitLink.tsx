import { useMutation } from "@tanstack/react-query";
import { AtSign, Camera, CheckCircle2, Clapperboard, Globe, Link2, MessageCircle, Search, Send, SquarePlay, Users } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Badge, Checkbox, Field, Input, Select, Textarea } from "@/components/ui/primitives";
import { FeedHero } from "@/pages/feed/FeedPage";
import { api } from "@/lib/api";
import { useCategories } from "@/services/queries";

const PLATFORMS: [RegExp, string, typeof Globe][] = [
  [/(^|\.)(facebook\.com|fb\.com|fb\.watch)$/, "Facebook", Users], [/(^|\.)instagram\.com$/, "Instagram", Camera],
  [/(^|\.)tiktok\.com$/, "TikTok", Clapperboard], [/(^|\.)(youtube\.com|youtu\.be)$/, "YouTube", SquarePlay],
  [/(^|\.)(x\.com|twitter\.com)$/, "X", AtSign], [/(^|\.)(t\.me|telegram\.me)$/, "Telegram", Send],
  [/(^|\.)(wa\.me|whatsapp\.com)$/, "WhatsApp", MessageCircle], [/(^|\.)(threads\.net|threads\.com)$/, "Threads", MessageCircle],
];
function detect(u: string): [string, typeof Globe] | null {
  try {
    const host = new URL(u.trim()).hostname.toLowerCase();
    const hit = PLATFORMS.find(([re]) => re.test(host));
    return hit ? [hit[1], hit[2]] : ["Website", Globe];
  } catch {
    return null;
  }
}
type Out = { code: string; status: string; duplicate: boolean; platform: string };
type Track = { code: string; status: string; status_label: string; submitted_at: string; reviewed_at: string | null; published_id: string | null };

function Tracker() {
  const [code, setCode] = useState("");
  const t = useMutation({ mutationFn: (c: string) => api.get<Track>("/link-submissions/track/", { params: { code: c } }).then((r) => r.data) });
  return (
    <div className="panel p-5">
      <h2 className="font-semibold">Check a submission</h2>
      <form onSubmit={(e) => { e.preventDefault(); if (code.trim()) t.mutate(code.trim()); }} className="mt-3 flex gap-2">
        <Input value={code} onChange={(e) => setCode(e.target.value)} placeholder="LS-XXXXXX" className="h-9 font-mono uppercase" aria-label="Tracking code" />
        <Button size="sm" variant="secondary" loading={t.isPending}><Search />Check</Button>
      </form>
      {t.isError && <p className="mt-2 text-sm text-danger">No submission with that code.</p>}
      {t.data && <p className="mt-3 text-sm">Status: <b>{t.data.status_label}</b>{t.data.published_id && <> · <Link to={`/alerts/${t.data.published_id}`} className="text-primary underline">see it published</Link></>}</p>}
    </div>
  );
}

export default function SubmitLink() {
  const { data: cats } = useCategories();
  const [url, setUrl] = useState("");
  const [desc, setDesc] = useState("");
  const [category, setCategory] = useState("");
  const [email, setEmail] = useState("");
  const [consent, setConsent] = useState(false);
  const [hp, setHp] = useState("");
  const platform = useMemo(() => detect(url), [url]);
  const m = useMutation({
    mutationFn: () => api.post<Out>("/link-submissions/", { url: url.trim(), description: desc.trim(), category, contact_email: email, consent, website: hp }).then((r) => r.data),
  });
  const err = (m.error as { response?: { data?: { error?: { fields?: Record<string, string[]> } } } } | null)?.response?.data?.error?.fields;
  const Icon = platform?.[1] ?? Link2;

  return (
    <>
      <FeedHero eyebrow="Submit a scam link" seed={27} title={<>Seen a scam post? <span className="ink-gradient">Send us the link.</span></>}
        description="Facebook, Instagram, TikTok, YouTube, X, Telegram, websites: paste the link and tell us what happened. A moderator reviews every submission before anything is published, and your details are never shown." />
      <div className="mx-auto grid max-w-7xl gap-8 px-4 py-10 sm:px-6 lg:grid-cols-[1fr_340px]">
        {m.isSuccess ? (
          <div className="panel flex flex-col items-start gap-3 p-8">
            <CheckCircle2 className="size-8 text-primary" />
            <h2 className="display-md">{m.data.duplicate ? "Someone already reported this link" : "Thanks, it's with our moderators"}</h2>
            <p className="text-muted">{m.data.duplicate ? "We've added your report to it, which helps us prioritise." : "We'll check the link and your description. Nothing is published until a moderator approves it."}</p>
            <p className="rounded-sg bg-surface-2 px-4 py-3 font-mono text-lg">{m.data.code}</p>
            <p className="text-sm text-muted">Keep this code to check the status.</p>
            <div className="flex gap-2"><Button onClick={() => { m.reset(); setUrl(""); setDesc(""); setConsent(false); }}>Submit another</Button>
              <Button asChild variant="secondary"><Link to="/recovery">Lost money? Get help</Link></Button></div>
          </div>
        ) : (
          <form onSubmit={(e) => { e.preventDefault(); m.mutate(); }} className="panel space-y-5 p-6">
            <Field label="Link to the post, page, video or website" htmlFor="url" error={err?.url?.[0]}>
              <div className="relative"><Icon className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
                <Input id="url" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://www.facebook.com/…" className="h-11 pl-9" required /></div>
            </Field>
            {platform && <p className="-mt-3 text-[13px] text-muted">Detected: <Badge>{platform[0]}</Badge>
              {["Facebook", "Instagram", "Threads", "Telegram", "WhatsApp"].includes(platform[0]) && " · we can't read posts on this platform automatically, so a moderator will open it by hand."}</p>}
            <Field label="What happened?" htmlFor="desc" hint="What the post offers or asks for, and how you came across it. Bangla or English." error={err?.description?.[0]}>
              <Textarea id="desc" rows={5} value={desc} onChange={(e) => setDesc(e.target.value)} required minLength={15} maxLength={2000}
                placeholder="যেমন: পেজটি বিকাশে অগ্রিম টাকা চায়, পণ্য পাঠায় না…" />
            </Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Type of scam" htmlFor="cat" optional><Select id="cat" value={category} onChange={(e) => setCategory(e.target.value)}>
                <option value="">Not sure</option>{cats?.map((c) => <option key={c.slug} value={c.slug}>{c.name}</option>)}</Select></Field>
              <Field label="Email for follow-up questions" htmlFor="email" optional hint="Private. Never published."><Input id="email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
            </div>
            <input type="text" name="website" value={hp} onChange={(e) => setHp(e.target.value)} tabIndex={-1} autoComplete="off" className="hidden" aria-hidden />
            <Checkbox checked={consent} onChange={(e) => setConsent(e.target.checked)} label="What I've written is true to the best of my knowledge"
              description="I understand ScamGuard reviews submissions before publishing, removes personal details, and may decline to publish." />
            {err?.consent && <p className="text-sm text-danger">{err.consent[0]}</p>}
            {m.isError && !err && <p className="text-sm text-danger">Couldn't submit right now. You may have reached the hourly limit; try again later.</p>}
            <Button size="lg" loading={m.isPending} disabled={!consent || !url.trim() || desc.trim().length < 15}>Submit for review</Button>
          </form>
        )}
        <aside className="space-y-4">
          <div className="panel space-y-3 p-5 text-sm">
            <h2 className="font-semibold">What happens next</h2>
            <ol className="list-decimal space-y-2 pl-4 text-muted">
              <li>We fetch the post's public preview where the platform allows it (official embed tools only).</li>
              <li>Our Bangla/English model suggests a category.</li>
              <li>A moderator checks it. Approved reports are published as <b>Community report</b>, with personal details removed.</li>
            </ol>
            <p className="text-[12.5px] text-muted">Don't include passwords, OTPs, or other people's phone numbers. For a full report with screenshots, use <Link to="/report" className="text-primary underline">Report a scam</Link>.</p>
          </div>
          <Tracker />
        </aside>
      </div>
    </>
  );
}
