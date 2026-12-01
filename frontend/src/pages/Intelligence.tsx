import { useState } from "react";
import { Link } from "react-router-dom";
import { AiLabel, CategoryChip, EmptyState, ErrorState, PageHeader, Pill } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Select, Skeleton } from "@/components/ui/primitives";
import { formatDate } from "@/lib/utils";
import { useCategories, useIntelligence } from "@/services/queries";

const SOURCES = [["", "All sources"], ["news", "News"], ["video", "Video"], ["community", "Community"], ["official", "Official"], ["editorial", "Editorial"]];

export default function Intelligence() {
  const [category, setCategory] = useState("");
  const [source, setSource] = useState("");
  const [page, setPage] = useState(1);
  const { data: cats } = useCategories();
  const { data, isLoading, isError, refetch } = useIntelligence({ category: category || undefined, source_type: source || undefined, page });

  return (
    <div className="mx-auto max-w-5xl space-y-8 px-4 py-10 sm:px-6">
      <PageHeader eyebrow="Intelligence briefs" title="Reviewed scam patterns, with sources"
        description="Each brief explains a pattern seen in the news, on video or in community reports. Every brief is checked by a moderator and links back to its sources." />
      <div className="flex flex-wrap gap-2">
        <Select value={category} onChange={(e) => { setCategory(e.target.value); setPage(1); }} className="w-auto min-w-48" aria-label="Category">
          <option value="">All categories</option>{cats?.map((c) => <option key={c.slug} value={c.slug}>{c.name}</option>)}
        </Select>
        <Select value={source} onChange={(e) => { setSource(e.target.value); setPage(1); }} className="w-auto" aria-label="Source">
          {SOURCES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </Select>
      </div>
      {isError ? <ErrorState onRetry={refetch} /> : isLoading ? <Skeleton className="h-64" /> : !data?.results.length ? (
        <EmptyState title="No reviewed briefs yet" body="Briefs appear when moderators approve intelligence from news, videos or reports." />
      ) : (
        <div className="divide-y divide-border rounded-sg border border-border bg-surface">
          {data.results.map((i) => (
            <Link key={i.id} to={`/intelligence/${i.id}`} className="block space-y-2 p-5 hover:bg-surface-2/50">
              <div className="flex flex-wrap items-center gap-2">
                <Pill>{i.source_type}</Pill><CategoryChip category={i.category} />
                <span className="ml-auto text-[12px] text-muted">{formatDate(i.published_at)}</span>
              </div>
              <h2 className="text-lg font-semibold leading-snug">{i.title}</h2>
              <p className="line-clamp-2 text-sm text-muted">{i.summary}</p>
              {i.ai_generated && <AiLabel model={i.ai_model} at={i.generated_at} />}
            </Link>
          ))}
        </div>
      )}
      {data && (data.next || data.previous) && (
        <div className="flex justify-center gap-2">
          <Button variant="secondary" disabled={!data.previous} onClick={() => setPage((p) => p - 1)}>Previous</Button>
          <Button variant="secondary" disabled={!data.next} onClick={() => setPage((p) => p + 1)}>Next</Button>
        </div>
      )}
    </div>
  );
}
