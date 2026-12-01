import { ExternalLink, MapPin, Play } from "lucide-react";
import { Link } from "react-router-dom";
import { AiLabel, CategoryChip, StatusBadge } from "@/components/common";
import { cn, taka, timeAgo } from "@/lib/utils";
import type { Article, News, PublicReport, Video } from "@/types/api";

export function ReportCard({ r, className }: { r: PublicReport; className?: string }) {
  return (
    <article className={cn("panel group relative flex flex-col gap-3 p-[var(--sg-pad)] transition-colors hover:border-primary/40", className)}>
      <div className="flex items-center justify-between gap-2">
        <span className="font-mono text-[11px] text-muted">{r.incident_code ?? "Community report"} · {timeAgo(r.created_at)}</span>
        <StatusBadge status={r.status} />
      </div>
      <h3 className="text-[15px] font-semibold leading-snug">{r.title}</h3>
      <p className="line-clamp-3 text-sm text-muted">{r.summary}</p>
      <div className="mt-auto flex flex-wrap items-center gap-x-3 gap-y-2 pt-1 text-[12.5px] text-muted">
        <CategoryChip category={r.category} />
        <span>{r.channel_label}</span>
        {r.division && <span className="inline-flex items-center gap-1"><MapPin className="size-3" />{r.division}</span>}
        {r.amount_lost_self_reported && (
          <span title="Self-reported, not independently confirmed">{taka(r.amount_lost_self_reported)} reported</span>
        )}
      </div>
    </article>
  );
}

export function NewsCard({ n, compact }: { n: News; compact?: boolean }) {
  return (
    <article className="panel flex flex-col gap-2.5 p-[var(--sg-pad)]">
      <div className="flex items-center justify-between gap-2 text-[12px] text-muted">
        <span className="font-medium text-foreground/80">{n.publisher}</span>
        <span>{timeAgo(n.published_at)}</span>
      </div>
      <a href={n.url} target="_blank" rel="noopener noreferrer" className="group">
        <h3 className="text-[15px] font-semibold leading-snug group-hover:text-primary">{n.title}</h3>
      </a>
      {!compact && (n.ai_summary ? (
        <div className="space-y-1.5 border-l-2 border-secondary/40 pl-3">
          <p className="text-sm text-foreground/85">{n.ai_summary}</p>
          <AiLabel model={n.ai_model} at={n.ai_generated_at} />
        </div>
      ) : n.description ? <p className="line-clamp-3 text-sm text-muted">{n.description}</p> : null)}
      <div className="mt-auto flex items-center justify-between gap-2 pt-1">
        <CategoryChip category={n.category} />
        <a href={n.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-[12.5px] font-medium text-muted hover:text-primary">
          Read at {n.publisher} <ExternalLink className="size-3" />
        </a>
      </div>
    </article>
  );
}

export function VideoThumb({ v, onPlay }: { v: Video; onPlay?: () => void }) {
  const inner = (
    <>
      <span className="relative block aspect-video overflow-hidden rounded-sg border border-border bg-surface-2">
        {v.thumbnail && <img src={v.thumbnail} alt="" loading="lazy" className="size-full object-cover transition-transform duration-300 group-hover:scale-[1.03]" />}
        <span className="absolute inset-0 grid place-items-center bg-black/10">
          <span className="grid size-11 place-items-center rounded-full bg-background/80 text-primary backdrop-blur"><Play className="ml-0.5 size-4 fill-current" /></span>
        </span>
        {!v.available && <span className="absolute left-2 top-2 rounded bg-danger px-1.5 py-0.5 text-[11px] font-medium text-on-danger">Unavailable</span>}
      </span>
      <span className="mt-2.5 line-clamp-2 block text-left text-[14px] font-medium leading-snug">{v.title}</span>
      <span className="mt-1 block text-left text-[12.5px] text-muted">{v.channel_title} · {timeAgo(v.published_at)}</span>
    </>
  );
  return onPlay ? <button onClick={onPlay} className="group block w-full">{inner}</button> : <Link to={`/videos?v=${v.video_id}`} className="group block">{inner}</Link>;
}

export function ArticleCard({ a }: { a: Article }) {
  return (
    <Link to={`/awareness/${a.slug}`} className="panel group flex flex-col gap-2 p-[var(--sg-pad)] hover:border-primary/40">
      <span className="eyebrow">{a.kind} · {a.reading_minutes} min</span>
      <h3 className="font-semibold leading-snug group-hover:text-primary">{a.title}</h3>
      <p className="line-clamp-2 text-sm text-muted">{a.summary}</p>
    </Link>
  );
}
