import { ArrowLeft, ExternalLink, Info, ShieldAlert } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { CategoryChip, EmptyState, ErrorState } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/primitives";
import { DemoBadge, EmbedPlayer, LabelBadge, SourceLine, VideoPlayer } from "@/features/feed/FeedCard";
import { formatDate, taka } from "@/lib/utils";
import { useFeedItem } from "@/services/queries";

const METHOD: Record<string, string> = {
  extractive: "Summary taken from the source's own description",
  edited: "Summary edited by a ScamGuard moderator",
  submission: "From the person who reported it, checked by a moderator. Personal details removed. Not independently verified.",
  demo: "Demo text",
};

function Row({ label, values }: { label: string; values?: (string | null | undefined)[] }) {
  const v = (values ?? []).filter(Boolean);
  if (!v.length) return null;
  return (
    <div className="grid grid-cols-[130px_1fr] gap-3 py-2.5 text-sm">
      <dt className="text-muted">{label}</dt>
      <dd className="flex flex-wrap gap-1.5">{v.map((x) => <span key={x} className="rounded-full bg-surface-2 px-2.5 py-0.5 text-[12.5px]">{x}</span>)}</dd>
    </div>
  );
}

export default function AlertDetail() {
  const { id } = useParams();
  const { data: it, isLoading, isError, refetch } = useFeedItem(id);
  if (isLoading) return <div className="mx-auto max-w-3xl space-y-4 px-4 py-12"><Skeleton className="h-10 w-3/4" /><Skeleton className="h-64" /></div>;
  if (isError) return <div className="mx-auto max-w-3xl px-4 py-12"><ErrorState message="This item isn't available. It may have been removed after review." onRetry={() => refetch()} /></div>;
  if (!it) return <EmptyState title="Not found" />;
  const a = it.attributes ?? {};
  const risk = a.financial_risk;
  return (
    <article className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
      <Link to="/alerts" className="mb-6 inline-flex items-center gap-1.5 text-sm text-muted hover:text-foreground"><ArrowLeft className="size-4" />All alerts</Link>
      <div className="mb-4 flex flex-wrap items-center gap-2">{it.is_demo && <DemoBadge />}<LabelBadge item={it} /><CategoryChip category={it.category} size="md" /></div>
      <h1 className="display-md">{it.title}</h1>
      <div className="mt-3"><SourceLine item={it} /></div>
      {it.video_id ? <div className="mt-6"><VideoPlayer item={it} /></div> : it.embed_url ? <div className="mt-6"><EmbedPlayer item={it} /></div> : null}
      {it.summary ? (
        <section className="mt-6 rounded-sg border-l-4 border-primary bg-surface p-5">
          <p className="text-[15.5px] leading-relaxed">{it.summary}</p>
          <p className="mt-3 inline-flex items-center gap-1.5 text-[12px] text-muted"><Info className="size-3.5" />
            {METHOD[it.summary_method] ?? (it.summary_method.startsWith("llm") ? "AI summary written only from the source's text" : "Summary")}</p>
        </section>
      ) : (
        <p className="mt-6 text-sm text-muted">The source didn't include a description. Read the full report at the source.</p>
      )}
      <Button asChild size="lg" className="mt-6"><a href={it.url} target="_blank" rel="noopener noreferrer nofollow">Read the original at {it.source_name} <ExternalLink /></a></Button>

      <dl className="mt-10 divide-y divide-border border-y border-border">
        <Row label="Platform" values={a.platform} />
        <Row label="Method" values={a.method} />
        <Row label="Who is targeted" values={a.target_audience} />
        <Row label="Warning signs" values={a.warning_signs} />
        <Row label="Financial risk" values={risk && risk.level !== "unknown" ? [`${risk.level}${risk.max_amount_bdt ? ` · ${taka(risk.max_amount_bdt)} mentioned` : ""}`] : []} />
        <Row label="Country" values={[a.country !== "Unknown" ? a.country : null]} />
        <Row label="Keywords" values={a.keywords} />
        <Row label="Published" values={[formatDate(it.published_at)]} />
        <Row label="Also reported by" values={it.also_reported_by} />
      </dl>
      {it.evidence_refs.length > 0 && (
        <section className="mt-8"><h2 className="mb-2 font-semibold">Evidence used to verify</h2>
          <ul className="space-y-1 text-sm">{it.evidence_refs.map((e) => <li key={e}><a className="text-primary underline underline-offset-4" href={e} target="_blank" rel="noopener noreferrer">{e}</a></li>)}</ul>
        </section>
      )}
      <aside className="mt-10 flex gap-3 rounded-sg bg-surface-2 p-4 text-[13px] text-muted">
        <ShieldAlert className="mt-0.5 size-4 shrink-0 text-secondary" />
        <p>ScamGuard collects public reports automatically and links every item to its source. Labels show how each item was published: <b>Reported by source</b> (an established outlet or official body), <b>AI detected</b> (classified automatically, awaiting review) or <b>Verified</b> (checked against evidence). Spotted a mistake? <Link to="/takedown" className="text-primary underline">Tell us</Link>.</p>
      </aside>
    </article>
  );
}
