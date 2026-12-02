import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight, BadgeCheck, CircleDashed, CircleOff, CircleX, Info, Send, Zap } from "lucide-react";
import { useMemo } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { EmptyState } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Badge, Segmented, Skeleton } from "@/components/ui/primitives";
import { FeedCard, UrlRow, VideoCard } from "@/features/feed/FeedCard";
import { type Embed, FacebookPage } from "@/features/network/FacebookPage";
import { KIND_STYLE, type PlatformNode, usePlatformNodes } from "@/features/network/data";
import { Legend, SourceNetwork } from "@/features/network/SourceNetwork";
import { api } from "@/lib/api";
import { compact } from "@/lib/utils";
import { useFeed, useSuspiciousUrls } from "@/services/queries";

const TABS = [
  { value: "all", label: "All sources" }, { value: "news", label: "News & TV" }, { value: "youtube", label: "YouTube" },
  { value: "facebook", label: "Facebook" }, { value: "social", label: "Social & community" }, { value: "threat", label: "Threat feeds" },
  { value: "official", label: "Official" },
];
const STATUS: Record<string, { label: string; tone: "primary" | "neutral" | "warning" | "danger"; icon: typeof Zap }> = {
  active: { label: "Working", tone: "primary", icon: Zap }, scheduled: { label: "Scheduled", tone: "neutral", icon: Zap }, pending_configuration: { label: "Needs access", tone: "neutral", icon: CircleDashed },
  error: { label: "Retrying", tone: "danger", icon: CircleX }, disabled: { label: "Paused", tone: "neutral", icon: CircleOff },
  unavailable: { label: "No supported API", tone: "warning", icon: CircleOff },
};

function StatusBadge({ s }: { s: string }) {
  const st = STATUS[s] ?? STATUS.disabled;
  return <Badge tone={st.tone}><st.icon className="size-3" />{st.label}</Badge>;
}

function SourceCard({ n }: { n: PlatformNode }) {
  const st = KIND_STYLE[n.kind] ?? KIND_STYLE.news;
  return (
    <article className="panel card-lift flex min-w-0 flex-col gap-3 p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[11px] font-medium uppercase tracking-widest" style={{ color: st.color }}>{st.label}</p>
          <h3 className="mt-1 truncate font-display text-[18px] font-semibold tracking-tight">{n.name}</h3>
        </div>
        <StatusBadge s={n.status} />
      </div>
      <p className="text-[12.5px] text-muted">{n.statusText}</p>
      <ul className="flex flex-wrap gap-1.5">
        {n.connectors.map((c) => (
          <li key={c.id} title={c.note || c.label} className="inline-flex max-w-full items-center gap-1.5 truncate rounded-full border border-border px-2 py-0.5 text-[11.5px]">
            <span className="size-1.5 rounded-full" style={{ background: c.status === "active" && c.enabled ? st.color : "#a09bb5" }} />
            {c.label.split(" (")[0]}{c.status === "active" && c.enabled ? ` · every ${c.interval_minutes} min` : ""}
          </li>
        ))}
      </ul>
      {n.connectors.find((c) => c.note) && n.status !== "active" && (
        <p className="flex gap-1.5 text-[12px] text-muted"><Info className="mt-0.5 size-3.5 shrink-0" />{n.connectors.find((c) => c.note)!.note}</p>
      )}
      {n.connectors.flatMap((c) => c.latest).slice(0, 3).length > 0 && (
        <ul className="space-y-1.5 border-t border-border pt-3">
          {Array.from(new Map(n.connectors.flatMap((c) => c.latest).map((l) => [l.id, l])).values()).slice(0, 3).map((l) => (
            <li key={l.id}><Link to={`/alerts/${l.id}`} className="line-clamp-1 text-[13px] hover:text-primary">{l.title}</Link></li>
          ))}
        </ul>
      )}
      <div className="mt-auto flex items-center justify-between pt-1 text-[12px] text-muted">
        <span>{compact(n.collected)} collected · {compact(n.published)} published</span>
        {n.website && <a href={n.website} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-0.5 hover:text-primary">Site <ArrowUpRight className="size-3" /></a>}
      </div>
    </article>
  );
}

function Grid({ nodes }: { nodes: PlatformNode[] }) {
  if (!nodes.length) return <EmptyState title="No sources here yet" />;
  return <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{nodes.map((n) => <SourceCard key={n.key} n={n} />)}</div>;
}

function YouTubeTab({ nodes }: { nodes: PlatformNode[] }) {
  const feed = useFeed({ section: "videos" });
  const vids = feed.data?.pages.flatMap((p) => p.results).slice(0, 9) ?? [];
  const channels = nodes.filter((n) => n.connectors.some((c) => c.type.startsWith("youtube")));
  return (
    <div className="space-y-10">
      <section>
        <h2 className="display-md mb-2">Latest scam videos</h2>
        <p className="mb-6 text-sm text-muted">From Bangladeshi TV and publisher channels. Press play to watch here.</p>
        {feed.isLoading ? <Skeleton className="h-60" /> : vids.length ? (
          <div className="grid gap-x-5 gap-y-8 sm:grid-cols-2 lg:grid-cols-3">{vids.map((v) => <VideoCard key={v.id} item={v} />)}</div>
        ) : <EmptyState title="No scam-related videos published yet" body="Channels are checked every hour; only videos about scams and fraud are kept." />}
      </section>
      <section><h2 className="mb-4 font-semibold">Channels and YouTube search</h2><Grid nodes={channels} /></section>
    </div>
  );
}

function FacebookTab({ nodes }: { nodes: PlatformNode[] }) {
  const { data: embeds } = useQuery({ queryKey: ["social-embeds"], queryFn: () => api.get<Embed[]>("/social-embeds/").then((r) => r.data) });
  const feed = useFeed({ q: "Facebook" });
  const items = feed.data?.pages.flatMap((p) => p.results).slice(0, 6) ?? [];
  const fbNodes = nodes.filter((n) => ["facebook", "instagram", "threads"].includes(n.key));
  return (
    <div className="space-y-10">
      <div className="grid gap-4 rounded-[22px] border border-border bg-surface p-6 lg:grid-cols-3">
        {[
          ["Official pages, live", "Warnings from Bangladesh Police, BGD e-GOV CIRT and bKash, shown with Facebook's own Page Plugin. Nothing is copied or stored."],
          ["Facebook scams in the news", "Alerts about fake pages, Marketplace fraud, hacked accounts and fake offers, collected from news and official sources."],
          ["You report, we review", "Seen a scam post? Submit the link. A moderator checks it before anything is published."],
        ].map(([t, d], i) => (
          <div key={t} className="flex gap-3"><span className="grid size-8 shrink-0 place-items-center rounded-full bg-[#1877f2]/10 font-display font-bold text-[#1877f2]">{i + 1}</span>
            <div><p className="font-semibold">{t}</p><p className="mt-1 text-[13px] text-muted">{d}</p></div></div>
        ))}
      </div>
      <section>
        <h2 className="display-md mb-6">From official Facebook pages</h2>
        {embeds?.length ? <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">{embeds.filter((e) => e.platform === "facebook").map((e) => <FacebookPage key={e.id} e={e} />)}</div>
          : <EmptyState title="No official pages added yet" body="Admins can add pages in Control Room → Sources." />}
      </section>
      <section>
        <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
          <h2 className="display-md">Facebook scam alerts</h2>
          <Button asChild variant="secondary"><Link to="/submit-link"><Send />Report a Facebook post</Link></Button>
        </div>
        {items.length ? <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">{items.map((it) => <FeedCard key={it.id} item={it} />)}</div>
          : <EmptyState title="No Facebook-related alerts yet" />}
      </section>
      <section>
        <h2 className="mb-2 font-semibold">Facebook, Instagram and Threads connections</h2>
        <p className="mb-4 max-w-3xl text-[13px] text-muted">Meta only allows reading other people's Pages with an approved app (Page Public Content Access), and Groups can't be read at all.
          ScamGuard never scrapes Facebook. What works today: the Page Plugin above, link previews (with a Meta token), and sharing ScamGuard's alerts to your own Facebook Page.</p>
        <Grid nodes={fbNodes} />
      </section>
    </div>
  );
}

function ThreatTab({ nodes }: { nodes: PlatformNode[] }) {
  const { data } = useSuspiciousUrls({ page_size: 10 });
  return (
    <div className="grid gap-8 lg:grid-cols-[1fr_380px]">
      <Grid nodes={nodes.filter((n) => n.kind === "threat_intel")} />
      <aside className="panel h-fit p-5">
        <h2 className="font-semibold">Newest Bangladesh-related links</h2>
        {data?.results.length ? <ul className="mt-2 divide-y divide-border">{data.results.map((u) => <UrlRow key={u.id} u={u} />)}</ul> : <p className="mt-3 text-sm text-muted">None listed yet.</p>}
        <Button asChild size="sm" className="mt-4"><Link to="/check-url">Check a link</Link></Button>
      </aside>
    </div>
  );
}

export default function Sources() {
  const [sp, setSp] = useSearchParams();
  const tab = sp.get("tab") ?? "all";
  const { nodes, isLoading } = usePlatformNodes();
  const by = useMemo(() => ({
    news: nodes.filter((n) => KIND_STYLE[n.kind]?.group === "news" && !n.key.startsWith("legacy")),
    social: nodes.filter((n) => KIND_STYLE[n.kind]?.group === "social" && !["facebook", "instagram", "threads"].includes(n.key)),
    official: nodes.filter((n) => n.kind === "government"),
  }), [nodes]);
  const active = nodes.filter((n) => n.status === "active").length;
  const collected = nodes.reduce((a, n) => a + n.collected, 0);

  return (
    <>
      <section className="ink grain relative overflow-hidden">
        <div className="glow absolute inset-0" />
        <div className="relative mx-auto grid max-w-7xl gap-6 px-4 pt-14 sm:px-6 lg:grid-cols-[0.9fr_1.4fr] lg:items-center lg:pt-10">
          <div className="lg:py-16">
            <p className="eyebrow mb-4 !text-[var(--sg-secondary)]">Live source network</p>
            <h1 className="display-lg text-white">Every source,<br />one living map.</h1>
            <p className="ink-muted mt-5 max-w-md text-[16px]">Each dot is a newspaper, TV channel, YouTube channel, social platform or security feed. Bright dots are working and send what they find to the ScamGuard core every hour. Drag to turn it; hover a dot for details.</p>
            <dl className="mt-8 grid max-w-md grid-cols-3 gap-4">
              {[[nodes.length, "sources"], [active || nodes.filter((n) => n.status === "scheduled").length, active ? "working now" : "scheduled"], [compact(collected), "items collected"]].map(([n, l]) => (
                <div key={l as string}><dt className="font-display text-[30px] font-semibold leading-none text-white">{n}</dt><dd className="ink-muted mt-1.5 text-[12px]">{l}</dd></div>
              ))}
            </dl>
            <Legend nodes={nodes} className="mt-8 text-white/85" />
          </div>
          <SourceNetwork className="h-[420px] sm:h-[560px] lg:h-[640px]" />
        </div>
      </section>
      <div className="sticky top-16 z-20 border-b border-border bg-background/85 backdrop-blur-xl">
        <div className="mx-auto max-w-7xl px-4 py-3 sm:px-6">
          <Segmented label="Source type" value={tab} onChange={(v) => setSp(v === "all" ? {} : { tab: v }, { replace: true })} options={TABS} />
        </div>
      </div>
      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6">
        {isLoading ? <Skeleton className="h-96" /> : (
          <>
            {tab === "all" && <Grid nodes={[...nodes].sort((a, b) => (a.status === "active" ? 0 : 1) - (b.status === "active" ? 0 : 1) || b.collected - a.collected)} />}
            {tab === "news" && <Grid nodes={by.news} />}
            {tab === "youtube" && <YouTubeTab nodes={nodes} />}
            {tab === "facebook" && <FacebookTab nodes={nodes} />}
            {tab === "social" && <Grid nodes={by.social} />}
            {tab === "threat" && <ThreatTab nodes={nodes} />}
            {tab === "official" && <Grid nodes={by.official} />}
          </>
        )}
        <p className="mt-10 flex items-center gap-2 text-[12.5px] text-muted"><BadgeCheck className="size-4 text-primary" />
          Every source is public and collected the permitted way: official feeds and APIs, robots.txt respected. <Link to="/about" className="text-primary underline">How we publish</Link></p>
      </div>
    </>
  );
}
