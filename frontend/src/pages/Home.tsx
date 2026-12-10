import { ArrowRight, ArrowUpRight, Bot, LifeBuoy, Link2, Radar, ShieldAlert } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { DynamicIcon, EmptyState, SectionHeading } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/primitives";
import { ArticleCard, ReportCard } from "@/features/cards";
import { PostCard } from "@/features/community/PostCard";
import { FeedCard, LabelBadge, SOURCE_TYPE, SourceLine, UrlRow, VideoCard } from "@/features/feed/FeedCard";
import { PixelField } from "@/features/feed/Pixels";
import { SourcesMarquee } from "@/features/home/Showcase";
import { compact } from "@/lib/utils";
import { useArticles, useFeedHome, usePosts, usePublicReports, useRecoveryGuides, useSiteConfig } from "@/services/queries";
import type { FeedHome, HomeSection } from "@/types/api";

const wrap = "mx-auto max-w-7xl px-4 sm:px-6";
type P = { s: HomeSection; d?: FeedHome };

const NotYet = ({ what }: { what: string }) => (
  <EmptyState icon={Radar} title={`No ${what} collected yet`} body="Sources are checked on a schedule. Real items appear here as soon as a source reports them." />
);

function QuickStats({ d }: P) {
  if (!d) return null;
  const items = [
    { n: d.counts.published, l: "alerts published", to: "/alerts" },
    { n: d.counts.last_24h, l: "collected in the last 24 hours", to: "/alerts" },
    { n: d.counts.sources, l: "sources with published items", to: "/about" },
    { n: d.counts.suspicious_urls, l: "suspicious BD-related links", to: "/suspicious-websites" },
  ];
  return (
    <section className="border-b border-border bg-surface">
      <div className={`${wrap} grid grid-cols-2 divide-border md:grid-cols-4 md:divide-x`}>
        {items.map((x) => (
          <Link key={x.l} to={x.to} className="group px-2 py-6 md:px-6">
            <p className="font-display text-[34px] font-semibold leading-none tracking-tight group-hover:text-primary">{compact(x.n)}</p>
            <p className="mt-1.5 text-[13px] text-muted">{x.l}</p>
          </Link>
        ))}
      </div>
    </section>
  );
}

function LatestAlerts({ s, d }: P) {
  return (
    <section className={`${wrap} pb-20 pt-10`}>
      <SectionHeading eyebrow="Live feed" title={s.title} to="/alerts" description={s.description || "Newest items from every source, as they're collected."} />
      {!d ? <Skeleton className="h-72" /> : d.latest.length === 0 ? <NotYet what="alerts" /> : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {d.latest.slice(0, 6).map((it, i) => <FeedCard key={it.id} item={it} className={i === 0 && it.thumbnail_url ? "lg:col-span-2 lg:row-span-2" : ""} />)}
        </div>
      )}
    </section>
  );
}

function Trending({ s, d }: P) {
  if (!d?.trending_categories.length) return null;
  const max = Math.max(...d.trending_categories.map((c) => c.count));
  return (
    <section className="border-y border-border bg-surface">
      <div className={`${wrap} py-20`}>
        <SectionHeading eyebrow="Last 7 days" title={s.title} to="/scams" linkLabel="All categories" />
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {d.trending_categories.map((c, i) => (
            <Link key={c.slug} to={`/alerts?category=${c.slug}`} className="card-lift group relative overflow-hidden rounded-sg border border-border bg-background p-5">
              <span className="absolute inset-x-0 bottom-0 h-1" style={{ background: c.color, width: `${(c.count / max) * 100}%` }} />
              <div className="flex items-start justify-between">
                <span className="grid size-10 place-items-center rounded-sg" style={{ background: `${c.color}1f`, color: c.color }}><DynamicIcon name={c.icon} className="size-5" /></span>
                <span className="font-mono text-[11px] text-muted">#{i + 1}</span>
              </div>
              <p className="mt-4 font-display text-[17px] font-semibold leading-tight">{c.name}</p>
              <p className="mt-1 text-[13px] text-muted">{c.count} {c.count === 1 ? "item" : "items"} this week</p>
            </Link>
          ))}
        </div>
      </div>
    </section>
  );
}

function AiDetected({ s, d }: P) {
  if (!d?.ai_detected.length) return null;
  return (
    <section className={`${wrap} py-20`}>
      <SectionHeading eyebrow="Under review" title={s.title} to="/alerts?label=ai_detected"
        description={s.description || "Found and classified automatically from community and social sources. Treat as early warnings."} />
      <ul className="panel divide-y divide-border">
        {d.ai_detected.map((it) => (
          <li key={it.id} className="flex flex-col gap-2 p-4 sm:flex-row sm:items-center sm:gap-5">
            <div className="min-w-0 flex-1">
              <SourceLine item={it} />
              <Link to={`/alerts/${it.id}`} className="mt-1 block font-medium leading-snug hover:text-primary">{it.title}</Link>
            </div>
            <div className="flex shrink-0 items-center gap-3">
              {it.category && <span className="text-[12px] text-muted">{it.category.name}</span>}
              <span className="font-mono text-[11px] text-muted" title="Classifier confidence">{Math.round(it.relevance * 100)}%</span>
              <LabelBadge item={it} />
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

function News({ s, d }: P) {
  return (
    <section className={`${wrap} py-20`}>
      <SectionHeading eyebrow="Traditional news" title={s.title} to="/scam-news"
        description={s.description || "Cybercrime and fraud reports from Bangladeshi newspapers, TV portals and official advisories."} />
      {!d ? <Skeleton className="h-60" /> : d.news.length === 0 ? <NotYet what="news" /> : (
        <div className="grid gap-x-8 gap-y-1 md:grid-cols-2">
          {d.news.map((it) => (
            <Link key={it.id} to={`/alerts/${it.id}`} className="group flex gap-4 border-b border-border py-4">
              <div className="min-w-0 flex-1"><SourceLine item={it} />
                <p className="mt-1.5 font-display text-[16.5px] font-semibold leading-snug group-hover:text-primary">{it.title}</p></div>
              <ArrowUpRight className="mt-1 size-4 shrink-0 text-muted group-hover:text-primary" />
            </Link>
          ))}
        </div>
      )}
    </section>
  );
}

function Videos({ s, d }: P) {
  return (
    <section className="bg-[color-mix(in_srgb,var(--sg-primary)_7%,var(--sg-background))]">
      <div className={`${wrap} py-20`}>
        <SectionHeading eyebrow="YouTube · Prominent news channels" title={s.title} to="/videos"
          description={s.description || "Video reports from verified Bangladeshi news & TV YouTube channels. Press play to watch without leaving ScamGuard."} />
        {!d ? <Skeleton className="h-60" /> : d.videos.length === 0 ? <NotYet what="videos" /> : (
          <div className="grid gap-x-5 gap-y-8 sm:grid-cols-2 lg:grid-cols-3">{d.videos.slice(0, 6).map((v) => <VideoCard key={v.id} item={v} />)}</div>
        )}
      </div>
    </section>
  );
}

function SocialMedia({ s, d }: P) {
  return (
    <section className={`${wrap} py-20`}>
      <SectionHeading eyebrow="Social media" title={s.title} to="/social-feed"
        description={s.description || "Public posts from community forums and authorised social channels, labelled until reviewed."} />
      {!d ? <Skeleton className="h-60" /> : d.social.length === 0 ? <NotYet what="social media posts" /> : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {d.social.slice(0, 6).map((it) => <FeedCard key={it.id} item={it} />)}
        </div>
      )}
    </section>
  );
}

function SourceWise({ s, d }: P) {
  if (!d?.by_source.length) return null;
  return (
    <section className={`${wrap} py-20`}>
      <SectionHeading eyebrow="By source" title={s.title} to="/about" linkLabel="All sources" />
      <div className="no-scrollbar -mx-4 flex snap-x gap-4 overflow-x-auto px-4 pb-2">
        {d.by_source.map((src) => {
          const T = SOURCE_TYPE[src.source_type] ?? SOURCE_TYPE.news;
          return (
            <div key={`${src.source_name}-${src.source_type}`} className="panel w-[300px] shrink-0 snap-start p-5">
              <div className="mb-3 flex items-center justify-between gap-2">
                <p className="flex min-w-0 items-center gap-2 font-semibold"><T.icon className="size-4 shrink-0 text-secondary" /><span className="truncate">{src.source_name}</span></p>
                <span className="font-mono text-[11px] text-muted">{src.n}</span>
              </div>
              <ul className="space-y-3">{src.latest.map((it) => (
                <li key={it.id}><Link to={`/alerts/${it.id}`} className="line-clamp-2 text-sm leading-snug hover:text-primary">{it.title}</Link></li>))}</ul>
            </div>
          );
        })}
      </div>
    </section>
  );
}

function MostReported({ s, d }: P) {
  if (!d?.most_reported.length) return null;
  const max = Math.max(...d.most_reported.map((x) => x.count));
  return (
    <section className={`${wrap} py-20`}>
      <SectionHeading eyebrow="From ScamGuard reports" title={s.title} to="/statistics" description="Counts of reports submitted to ScamGuard, including ones still under review." />
      <div className="space-y-3">{d.most_reported.map((r) => (
        <Link key={r.slug} to={`/scams/${r.slug}`} className="group grid grid-cols-[minmax(0,180px)_1fr_auto] items-center gap-4">
          <span className="truncate text-sm group-hover:text-primary">{r.name}</span>
          <span className="h-3 overflow-hidden rounded-full bg-surface-2"><span className="block h-full rounded-full bg-gradient-to-r from-[var(--sg-primary)] to-[var(--sg-secondary)]" style={{ width: `${(r.count / max) * 100}%` }} /></span>
          <span className="font-mono text-[12px] text-muted">{r.count}</span>
        </Link>))}</div>
    </section>
  );
}

function SuspiciousUrls({ s, d }: P) {
  return (
    <section className={`${wrap} py-20`}>
      <div className="grid gap-8 lg:grid-cols-[1fr_1.1fr]">
        <div className="relative overflow-hidden rounded-sg-lg bg-[var(--sg-text)] p-8 text-[var(--sg-background)]">
          <PixelField className="absolute -right-4 top-0 h-full w-2/3 opacity-60" cols={14} rows={12} seed={9} />
          <div className="relative">
            <ShieldAlert className="size-7 text-[var(--sg-secondary)]" />
            <h2 className="display-md mt-4 text-[var(--sg-background)]">Got a link in an SMS or Messenger?</h2>
            <p className="mt-3 max-w-sm text-[15px] opacity-75">Check it against phishing feeds and look-alike brand patterns before you open it.</p>
            <Button asChild size="lg" className="mt-6"><Link to="/check-url">Check a link <ArrowRight /></Link></Button>
          </div>
        </div>
        <div>
          <SectionHeading eyebrow="Threat feeds" title={s.title} to="/suspicious-websites" />
          {!d ? <Skeleton className="h-60" /> : d.suspicious_urls.length === 0 ? (
            <EmptyState icon={Link2} title="No Bangladesh-related links listed yet" body="Public phishing feeds are checked several times a day." />
          ) : <ul className="divide-y divide-border">{d.suspicious_urls.map((u) => <UrlRow key={u.defanged} u={u} />)}</ul>}
        </div>
      </div>
    </section>
  );
}

function RecentReports({ s }: P) {
  const { data } = usePublicReports({ page_size: 3 });
  if (!data?.results.length) return null;
  return (
    <section className={`${wrap} py-20`}>
      <SectionHeading eyebrow="Community" title={s.title} to="/community" />
      <div className="grid gap-4 md:grid-cols-3">{data.results.slice(0, 3).map((r) => <ReportCard key={r.id} r={r} />)}</div>
    </section>
  );
}

function VictimStories({ s }: P) {
  const { data } = usePosts({ kind: "story", featured: 1 });
  const items = data?.pages[0]?.results.slice(0, 2) ?? [];
  if (!items.length) return null;
  return (
    <section className={`${wrap} py-20`}>
      <SectionHeading eyebrow="First-hand" title={s.title} to="/stories" />
      <div className="grid gap-4 md:grid-cols-2">{items.map((p) => <PostCard key={p.id} post={p} />)}</div>
    </section>
  );
}

function Guides({ s, d }: P) {
  const { data } = useArticles({ page_size: 4 });
  const list = data?.results ?? [];
  if (!list.length && !d?.awareness.length) return null;
  return (
    <section className="border-t border-border bg-surface">
      <div className={`${wrap} py-20`}>
        <SectionHeading eyebrow="Awareness" title={s.title} to="/awareness" />
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">{list.slice(0, 4).map((a) => <ArticleCard key={a.slug} a={a} />)}</div>
      </div>
    </section>
  );
}

function Recovery({ s }: P) {
  const { data } = useRecoveryGuides();
  if (!data?.length) return null;
  return (
    <section className={`${wrap} py-20`}>
      <SectionHeading eyebrow="Account recovery" title={s.title} to="/recovery" />
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {data.slice(0, 4).map((g) => (
          <Link key={g.slug} to={`/recovery/${g.slug}`} className="panel card-lift flex items-center gap-3 p-4">
            <span className="grid size-9 place-items-center rounded-sg bg-surface-2 text-secondary"><LifeBuoy className="size-4" /></span>
            <span className="text-sm font-medium">{g.title}</span>
          </Link>
        ))}
      </div>
    </section>
  );
}

const QUESTIONS = ["Someone asked for my bKash OTP. What now?", "How do I check if a job offer is real?", "My Facebook was hacked. Where do I start?"];
function Assistant({ s }: P) {
  return (
    <section className={`${wrap} pb-16 pt-6`}>
      <div className="relative overflow-hidden rounded-sg-lg border border-border bg-surface p-6 md:p-10">
        <PixelField className="absolute -right-6 -top-6 h-48 w-80 opacity-50" cols={16} rows={9} seed={23} />
        <div className="relative grid gap-6 md:grid-cols-[1fr_1.2fr] md:items-center">
          <div className="space-y-3">
            <p className="eyebrow flex items-center gap-2"><Bot className="size-3.5 text-primary" /> CyberAid</p>
            <h2 className="display-md">{s.title}</h2>
            <p className="text-sm text-muted">{s.description || "Answers come from ScamGuard's reviewed guides, with links. If it doesn't know, it says so."}</p>
          </div>
          <div className="space-y-2">{QUESTIONS.map((q) => (
            <Link key={q} to={`/cyberaid?q=${encodeURIComponent(q)}`} className="flex items-center justify-between gap-3 rounded-sg border border-border bg-background px-4 py-3 text-sm hover:border-primary/50">
              {q}<ArrowRight className="size-4 shrink-0 text-muted" /></Link>))}</div>
        </div>
      </div>
    </section>
  );
}

const SECTIONS: Record<string, (p: P) => JSX.Element | null> = {
  sources_marquee: () => <SourcesMarquee />, quick_stats: QuickStats, latest_alerts: LatestAlerts, trending_categories: Trending, ai_detected: AiDetected,
  news: News, videos: Videos, social: SocialMedia, source_wise: SourceWise, most_reported: MostReported, suspicious_urls: SuspiciousUrls,
  recent_reports: RecentReports, victim_stories: VictimStories, guides: Guides, recovery: Recovery, assistant: Assistant,
};

// Keep fetched news and alerts at the top of the dashboard before stats and awareness sections.
const PRIORITY: Record<string, number> = {
  latest_alerts: 0,
  news: 1,
  videos: 2,
  social: 3,
  ai_detected: 4,
  source_wise: 5,
  sources_marquee: 6,
  quick_stats: 7,
};

export default function Home() {
  const [params] = useSearchParams();
  const preview = params.get("preview") === "1";
  const { data: site, isLoading } = useSiteConfig(preview);
  const { data: feed } = useFeedHome();
  if (isLoading) return <div className={`${wrap} space-y-4 py-20`}><Skeleton className="h-16 w-2/3" /><Skeleton className="h-10 w-1/2" /></div>;
  const sections = (site?.homepage ?? [])
    .filter((s) => SECTIONS[s.key] && (!preview || s.is_enabled))
    .sort((a, b) => (PRIORITY[a.key] ?? 100 + a.order) - (PRIORITY[b.key] ?? 100 + b.order));
  return (
    <>
      {site?.preview && <div className="border-b border-warning/30 bg-warning/10 py-2 text-center text-[13px] text-warning">Previewing the unpublished homepage layout</div>}
      {sections.map((s) => {
        const C = SECTIONS[s.key];
        return <C key={s.key} s={s} d={feed} />;
      })}
    </>
  );
}
