import { useMutation } from "@tanstack/react-query";
import { AlertOctagon, CheckCircle2, CircleHelp, Link2, ShieldAlert } from "lucide-react";
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Badge, Input } from "@/components/ui/primitives";
import { FeedHero } from "@/pages/feed/FeedPage";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { UrlCheck } from "@/types/api";

const VERDICT = {
  dangerous: { label: "Dangerous", tone: "bg-danger text-on-danger", icon: AlertOctagon, body: "This link is listed by a threat feed or flagged by a security service. Don't open it, and don't enter any details." },
  suspicious: { label: "Looks suspicious", tone: "bg-warning text-white", icon: ShieldAlert, body: "No feed lists it, but it shows warning signs. Treat it as unsafe unless you can confirm it through an official channel." },
  no_known_threats: { label: "No known threats", tone: "bg-primary text-on-primary", icon: CheckCircle2, body: "Nothing we checked flags this link. That isn't a guarantee: new scam sites appear daily." },
};
const SERVICE: Record<string, string> = { clean: "No match", flagged: "Flagged", unknown: "Not scanned before", not_configured: "Not connected", error: "Unavailable" };

export default function CheckUrl() {
  const [sp] = useSearchParams();
  const [url, setUrl] = useState(sp.get("url") ?? "");
  const m = useMutation({ mutationFn: (u: string) => api.post<UrlCheck>("/check-url/", { url: u }).then((r) => r.data) });
  const r = m.data;
  const v = r ? VERDICT[r.verdict] : null;
  return (
    <>
      <FeedHero eyebrow="Check a suspicious URL" seed={11} title={<>Paste the link <span className="ink-gradient">before</span> you tap it.</>}
        description="We compare it with Bangladesh-related phishing and malware feeds, look for look-alike brand names and other warning signs, and ask Google Safe Browsing and VirusTotal when they're connected.">
        <form onSubmit={(e) => { e.preventDefault(); if (url.trim()) m.mutate(url.trim()); }} className="flex max-w-2xl gap-2">
          <div className="relative flex-1"><Link2 className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
            <Input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="e.g. bkash-offer-bd.xyz/login" className="h-12 pl-9 text-[15px]" aria-label="Link to check" /></div>
          <Button size="lg" className="h-12" loading={m.isPending}>Check link</Button>
        </form>
        {m.isError && <p className="mt-3 text-sm text-danger">Couldn't check that link right now. Try again in a minute.</p>}
      </FeedHero>
      <div className="mx-auto max-w-4xl px-4 py-10 sm:px-6">
        {!r ? (
          <p className="text-sm text-muted">The link is only checked, never opened by our server. Checks are rate-limited to keep the service free.</p>
        ) : (
          <div className="space-y-6">
            <div className={cn("flex items-start gap-4 rounded-sg p-6", v!.tone)}>
              {v && <v.icon className="mt-1 size-7 shrink-0" />}
              <div><p className="display-md">{v!.label}</p><p className="mt-1 text-[15px] opacity-90">{v!.body}</p>
                <p className="mt-2 break-all font-mono text-[12px] opacity-80">{r.domain}</p></div>
            </div>
            {r.listed && <div className="panel p-5 text-sm"><b>Listed by:</b> {r.listed.sources.join(", ")} · {r.listed.threat_type}{r.listed.target_brand ? ` · imitates ${r.listed.target_brand}` : ""}</div>}
            {r.same_domain_listed > 0 && <div className="panel p-5 text-sm">{r.same_domain_listed} other link(s) on this domain are listed by threat feeds.</div>}
            <section>
              <h2 className="mb-3 font-semibold">Warning signs in the link</h2>
              {r.signals.length === 0 ? <p className="text-sm text-muted">None found.</p> : (
                <ul className="space-y-2">{r.signals.map((s) => (
                  <li key={s.label} className="panel flex gap-3 p-4"><Badge tone={s.severity === "high" ? "danger" : s.severity === "medium" ? "warning" : "neutral"}>{s.severity}</Badge>
                    <div><p className="text-sm font-medium">{s.label}</p><p className="text-[13px] text-muted">{s.detail}</p></div></li>))}</ul>
              )}
            </section>
            <section>
              <h2 className="mb-3 font-semibold">Security services</h2>
              <ul className="grid gap-2 sm:grid-cols-2">{r.services.map((s) => (
                <li key={s.service} className="panel flex items-center justify-between p-4 text-sm"><span>{s.service}</span>
                  <Badge tone={s.status === "flagged" ? "danger" : s.status === "clean" ? "primary" : "neutral"}>
                    {s.status === "not_configured" && <CircleHelp className="size-3" />}{SERVICE[s.status]}</Badge></li>))}</ul>
            </section>
            <p className="text-[13px] text-muted">{r.note} Lost money already? <Link className="text-primary underline" to="/recovery">See what to do now</Link> or <Link className="text-primary underline" to="/report">report it</Link>.</p>
          </div>
        )}
      </div>
    </>
  );
}
