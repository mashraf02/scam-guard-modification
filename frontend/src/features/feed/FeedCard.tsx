import { BadgeCheck, ExternalLink, FlaskConical, Globe, Newspaper, Play, Radio, ShieldAlert, Sparkles, Tv, Users } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { CategoryChip } from "@/components/common";
import { Badge } from "@/components/ui/primitives";
import { cn, taka, timeAgo } from "@/lib/utils";
import type { FeedItem, SuspiciousUrl } from "@/types/api";

export const SOURCE_TYPE: Record<string, { label: string; icon: typeof Newspaper }> = {
  news: { label: "Newspaper", icon: Newspaper }, tv: { label: "TV news", icon: Tv }, social: { label: "Social media", icon: Users },
  video: { label: "Video", icon: Play }, messaging: { label: "Messaging", icon: Radio }, search: { label: "News search", icon: Globe },
  community: { label: "Community", icon: Users }, threat_intel: { label: "Threat feed", icon: ShieldAlert },
  government: { label: "Official", icon: BadgeCheck },
};

/** Publishing rule shown on every item, so readers always know how much to trust it. */
export function LabelBadge({ item }: { item: Pick<FeedItem, "label" | "verification_status"> }) {
  if (item.label === "verified" || item.verification_status === "verified")
    return <Badge tone="primary" title="Checked by a moderator against linked evidence"><BadgeCheck className="size-3" />Verified</Badge>;
  if (item.label === "community")
    return <Badge tone="secondary" title="Submitted by ScamGuard users and checked by a moderator. Still an allegation, not a verified finding."><Users className="size-3" />Community report · reviewed</Badge>;
  if (item.label === "ai_detected")
    return <Badge tone="warning" title="Found and classified automatically. A moderator hasn't reviewed it yet."><Sparkles className="size-3" />AI detected · under review</Badge>;
  return <Badge tone="neutral" title="Published as reported by the original source">Reported by source</Badge>;
}

export function DemoBadge() {
  return <Badge tone="danger" title="Sample data for testing. Not a real incident."><FlaskConical className="size-3" />Demo data</Badge>;
}

const LANG: Record<string, string> = { bn: "বাংলা", en: "English", mixed: "Mixed", "bn-Latn": "Banglish" };

export function SourceLine({ item }: { item: FeedItem }) {
  const st = SOURCE_TYPE[item.source_type] ?? SOURCE_TYPE.news;
  return (
    <div className="flex min-w-0 items-center gap-2 text-[12px] text-muted">
      <st.icon className="size-3.5 shrink-0" aria-hidden />
      <span className="truncate font-medium text-foreground/85">{item.source_name}</span>
      <span aria-hidden>·</span>
      <time dateTime={item.published_at ?? item.collected_at} className="shrink-0">{timeAgo(item.published_at ?? item.collected_at)}</time>
      {LANG[item.language] && <span className="hidden shrink-0 sm:inline">· {LANG[item.language]}</span>}
    </div>
  );
}

export function FeedCard({ item, variant = "card", className }: { item: FeedItem; variant?: "card" | "row"; className?: string }) {
  const risk = item.attributes?.financial_risk;
  const meta = [...(item.attributes?.platform ?? []).slice(0, 2), ...(item.attributes?.method ?? []).slice(0, 1)];
  return (
    <article className={cn("panel card-lift group relative flex flex-col gap-3 p-[var(--sg-pad)]", variant === "row" && "sm:flex-row sm:items-start", className)}>
      {item.thumbnail_url && variant === "card" && !item.video_id && (
        <img src={item.thumbnail_url} alt="" loading="lazy" referrerPolicy="no-referrer"
          className="-mx-[var(--sg-pad)] -mt-[var(--sg-pad)] mb-1 aspect-[16/8] w-[calc(100%+2*var(--sg-pad))] max-w-none rounded-t-sg object-cover"
          onError={(e) => ((e.target as HTMLImageElement).style.display = "none")} />
      )}
      <div className="flex min-w-0 flex-1 flex-col gap-2.5">
        <SourceLine item={item} />
        <div className="flex flex-wrap gap-1.5">{item.is_demo && <DemoBadge />}<LabelBadge item={item} /></div>
        <Link to={`/alerts/${item.id}`} className="after:absolute after:inset-0">
          <h3 className="font-display text-[17px] font-semibold leading-snug tracking-tight group-hover:text-primary">{item.title}</h3>
        </Link>
        {item.summary && <p className="line-clamp-3 text-sm text-muted">{item.summary}</p>}
        <div className="relative z-10 mt-auto flex flex-wrap items-center gap-x-3 gap-y-2 pt-1 text-[12px] text-muted">
          <CategoryChip category={item.category} />
          {meta.map((m) => <span key={m}>{m}</span>)}
          {risk && risk.level !== "unknown" && (
            <span className={cn("font-medium", risk.level === "high" ? "text-danger" : risk.level === "medium" ? "text-warning" : "")}>
              {risk.max_amount_bdt ? `${taka(risk.max_amount_bdt)} mentioned` : `${risk.level} risk`}
            </span>
          )}
          <a href={item.url} target="_blank" rel="noopener noreferrer nofollow" className="ml-auto inline-flex items-center gap-1 font-medium text-foreground/80 hover:text-primary">
            Source <ExternalLink className="size-3" />
          </a>
        </div>
        {item.also_reported_by.length > 0 && (
          <p className="text-[11.5px] text-muted">Also reported by {item.also_reported_by.slice(0, 3).join(", ")}{item.also_reported_by.length > 3 ? ` +${item.also_reported_by.length - 3}` : ""}</p>
        )}
      </div>
    </article>
  );
}

/** Official TikTok player (from TikTok's own oEmbed), loaded only when the reader presses play. */
export function EmbedPlayer({ item }: { item: FeedItem }) {
  const [on, setOn] = useState(false);
  return (
    <div className="relative mx-auto aspect-[9/16] max-h-[640px] w-full max-w-[360px] overflow-hidden rounded-sg bg-black">
      {on ? <iframe className="absolute inset-0 size-full" src={item.embed_url} title={item.title} loading="lazy" allow="encrypted-media; fullscreen; picture-in-picture" allowFullScreen />
        : (
          <button type="button" onClick={() => setOn(true)} className="group absolute inset-0" aria-label={`Play: ${item.title}`}>
            {item.thumbnail_url && <img src={item.thumbnail_url} alt="" loading="lazy" referrerPolicy="no-referrer" className="size-full object-cover" />}
            <span className="absolute left-1/2 top-1/2 grid size-14 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full bg-white/95 text-[var(--sg-primary)] shadow-lg group-hover:scale-110"><Play className="ml-0.5 size-6 fill-current" /></span>
          </button>
        )}
    </div>
  );
}

/** YouTube video that plays right here (privacy-enhanced embed, loaded only when the reader presses play). */
export function VideoPlayer({ item, autoplay = false }: { item: FeedItem; autoplay?: boolean }) {
  const [playing, setPlaying] = useState(autoplay);
  const thumb = item.thumbnail_url || `https://i.ytimg.com/vi/${item.video_id}/hqdefault.jpg`;
  if (!item.embeddable)
    return (
      <a href={item.url} target="_blank" rel="noopener noreferrer" className="relative block aspect-video overflow-hidden rounded-sg bg-surface-2">
        <img src={thumb} alt="" className="size-full object-cover opacity-70" loading="lazy" />
        <span className="absolute inset-0 grid place-items-center text-sm font-medium">Watch on YouTube <ExternalLink className="ml-1 inline size-3.5" /></span>
      </a>
    );
  return (
    <div className="relative aspect-video overflow-hidden rounded-sg bg-black">
      {playing ? (
        <iframe className="absolute inset-0 size-full" title={item.title} loading="lazy"
          src={`https://www.youtube-nocookie.com/embed/${item.video_id}?autoplay=1&rel=0&modestbranding=1`}
          allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
          referrerPolicy="strict-origin-when-cross-origin" allowFullScreen />
      ) : (
        <button type="button" onClick={() => setPlaying(true)} className="group absolute inset-0" aria-label={`Play video: ${item.title}`}>
          <img src={thumb} alt="" loading="lazy" className="size-full object-cover transition-transform duration-300 group-hover:scale-[1.03]" />
          <span className="absolute inset-0 bg-gradient-to-t from-black/60 via-transparent to-transparent" />
          <span className="absolute left-1/2 top-1/2 grid size-14 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full bg-white/95 text-[var(--sg-primary)] shadow-lg transition-transform group-hover:scale-110">
            <Play className="ml-0.5 size-6 fill-current" />
          </span>
        </button>
      )}
    </div>
  );
}

export function VideoCard({ item }: { item: FeedItem }) {
  return (
    <article className="flex flex-col gap-2.5">
      {item.video_id ? <VideoPlayer item={item} /> : item.embed_url ? <EmbedPlayer item={item} /> : null}
      <SourceLine item={item} />
      <Link to={`/alerts/${item.id}`}><h3 className="font-display text-[15.5px] font-semibold leading-snug hover:text-primary">{item.title}</h3></Link>
      <div className="flex flex-wrap items-center gap-2"><LabelBadge item={item} />{item.is_demo && <DemoBadge />}<CategoryChip category={item.category} /></div>
    </article>
  );
}

export function UrlRow({ u }: { u: SuspiciousUrl }) {
  return (
    <li className="flex items-center gap-3 py-2.5">
      <span className={cn("size-2 shrink-0 rounded-[2px]", u.threat_type === "malware" ? "bg-danger" : "bg-secondary")} aria-hidden />
      <div className="min-w-0 flex-1">
        <p className="truncate font-mono text-[12.5px]" title="Defanged: brackets stop it being clickable">{u.defanged}</p>
        <p className="text-[11.5px] text-muted">{u.threat_type}{u.target_brand ? ` · targets ${u.target_brand}` : ""} · {u.sources.join(", ")} · {timeAgo(u.first_seen)}</p>
      </div>
    </li>
  );
}
