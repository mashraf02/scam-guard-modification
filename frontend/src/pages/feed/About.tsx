import { useQuery } from "@tanstack/react-query";
import { BadgeCheck, CircleDashed, CircleOff, CircleX, Sparkles, Zap } from "lucide-react";
import { Badge } from "@/components/ui/primitives";
import { SOURCE_TYPE } from "@/features/feed/FeedCard";
import { FeedHero } from "@/pages/feed/FeedPage";
import { api } from "@/lib/api";
import { timeAgo } from "@/lib/utils";

type Src = { platform: string; kind: string; name: string; status: string; enabled: boolean; last_success_at: string | null; website: string; note: string };
const STATUS: Record<string, { label: string; tone: "primary" | "neutral" | "warning" | "danger"; icon: typeof Zap }> = {
  active: { label: "Working", tone: "primary", icon: Zap }, pending_configuration: { label: "Needs access", tone: "neutral", icon: CircleDashed },
  error: { label: "Problem", tone: "danger", icon: CircleX }, disabled: { label: "Paused", tone: "neutral", icon: CircleOff },
  unavailable: { label: "No supported API", tone: "warning", icon: CircleOff },
};

const RULES = [
  { icon: BadgeCheck, t: "Reported by source", d: "Established newspapers, TV channels and official bodies (like BGD e-GOV CIRT) are published automatically with a link back to the original." },
  { icon: Sparkles, t: "AI detected · under review", d: "Items from community sources are published only when the classifier is very confident, and labelled until a moderator reviews them." },
  { icon: CircleDashed, t: "Your reports stay private", d: "Reports submitted to ScamGuard are reviewed before anything is shown, and personal details are never published." },
  { icon: BadgeCheck, t: "Verified needs evidence", d: "An item is marked Verified only after a moderator attaches the evidence it was checked against." },
];

export default function About() {
  const { data } = useQuery({ queryKey: ["public-sources"], queryFn: () => api.get<Src[]>("/sources/").then((r) => r.data) });
  const groups = (data ?? []).reduce<Record<string, Src[]>>((m, s) => ((m[s.kind] ||= []).push(s), m), {});
  return (
    <>
      <FeedHero eyebrow="About ScamGuard" seed={19} title={<>Public scam intelligence for <span className="ink-gradient">Bangladesh</span>, in one place.</>}
        description="ScamGuard reads newspapers, TV news, YouTube, official advisories, community forums and cybersecurity feeds around the clock, keeps what's about scams and fraud, and links every item back to where it came from. It never invents incidents, victims or numbers." />
      <div className="mx-auto max-w-7xl space-y-14 px-4 py-12 sm:px-6">
        <section>
          <h2 className="display-md mb-6">How items get published</h2>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">{RULES.map((r) => (
            <div key={r.t} className="panel p-5"><r.icon className="mb-3 size-5 text-primary" /><h3 className="font-semibold">{r.t}</h3><p className="mt-1.5 text-sm text-muted">{r.d}</p></div>))}</div>
        </section>
        <section>
          <h2 className="display-md mb-2">Where we look</h2>
          <p className="mb-6 max-w-2xl text-sm text-muted">Live status of every source. Some platforms don't offer a public API for this kind of monitoring; those are listed honestly instead of being scraped.</p>
          <div className="grid gap-6 lg:grid-cols-2">{Object.entries(groups).map(([kind, rows]) => {
            const K = SOURCE_TYPE[kind] ?? SOURCE_TYPE.news;
            return (
              <div key={kind} className="panel min-w-0 p-5">
                <h3 className="mb-3 flex items-center gap-2 font-semibold"><K.icon className="size-4 text-secondary" />{K.label === "Threat feed" ? "Cybersecurity feeds" : K.label === "Official" ? "Official & government" : `${K.label} sources`}</h3>
                <ul className="divide-y divide-border">{rows.map((s) => {
                  const st = s.status === "active" && !s.last_success_at ? { label: "Scheduled", tone: "neutral" as const, icon: Zap } : STATUS[s.status] ?? STATUS.disabled;
                  return (
                    <li key={s.name} className="flex items-center gap-3 py-2 text-sm">
                      <span className="min-w-0 flex-1 truncate" title={s.note || undefined}>{s.name}</span>
                      {s.last_success_at && <span className="hidden text-[12px] text-muted sm:inline">checked {timeAgo(s.last_success_at)}</span>}
                      <Badge tone={st.tone}><st.icon className="size-3" />{st.label}</Badge>
                    </li>);
                })}</ul>
              </div>);
          })}</div>
        </section>
      </div>
    </>
  );
}
