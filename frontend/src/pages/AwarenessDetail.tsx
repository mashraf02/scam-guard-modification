import { ArrowLeft, Bot, Flag } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { CategoryChip, ErrorState, Markdown } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/primitives";
import { formatDate } from "@/lib/utils";
import { useArticle } from "@/services/queries";

export default function AwarenessDetail() {
  const { slug } = useParams();
  const { data: a, isLoading, isError } = useArticle(slug);
  if (isLoading) return <div className="mx-auto max-w-2xl space-y-3 px-4 py-12"><Skeleton className="h-10" /><Skeleton className="h-80" /></div>;
  if (isError || !a) return <div className="mx-auto max-w-2xl px-4 py-12"><ErrorState message="This guide isn't available." /></div>;
  return (
    <article className="mx-auto max-w-2xl px-4 py-10 sm:px-6">
      <Link to="/awareness" className="inline-flex items-center gap-1.5 text-[13px] text-muted hover:text-foreground"><ArrowLeft className="size-4" /> Awareness library</Link>
      <header className="mt-6 space-y-3 border-b border-border pb-6">
        <p className="eyebrow">{a.kind} · {a.reading_minutes} min read · Updated {formatDate(a.updated_at)}</p>
        <h1 className="text-3xl font-semibold leading-tight md:text-4xl">{a.title}</h1>
        <p className="text-[17px] text-muted">{a.summary}</p>
        <CategoryChip category={a.category} size="md" />
      </header>
      <div className="py-6"><Markdown>{a.body || ""}</Markdown></div>
      {a.sources && a.sources.length > 0 && (
        <div className="border-t border-border pt-4"><p className="eyebrow mb-2">Sources</p>
          {a.sources.map((s) => <a key={s.url} href={s.url} target="_blank" rel="noopener noreferrer" className="block text-sm text-primary">{s.title}</a>)}
        </div>
      )}
      <div className="panel mt-8 flex flex-wrap items-center justify-between gap-3 p-5">
        <p className="text-sm">Still unsure what to do?</p>
        <div className="flex gap-2">
          <Button asChild variant="secondary" size="sm"><Link to={`/cyberaid?q=${encodeURIComponent(a.title)}`}><Bot /> Ask CyberAid</Link></Button>
          <Button asChild size="sm"><Link to="/report"><Flag /> Report a scam</Link></Button>
        </div>
      </div>
    </article>
  );
}
