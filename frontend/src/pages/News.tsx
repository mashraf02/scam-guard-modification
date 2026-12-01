import { Search } from "lucide-react";
import { useState } from "react";
import { EmptyState, ErrorState, PageHeader } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input, Select, Skeleton } from "@/components/ui/primitives";
import { NewsCard } from "@/features/cards";
import { useCategories, useNews } from "@/services/queries";

export default function NewsPage() {
  const [category, setCategory] = useState("");
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const { data: cats } = useCategories();
  const { data, isLoading, isError, refetch } = useNews({ category: category || undefined, search: search || undefined, page });
  return (
    <div className="mx-auto max-w-6xl space-y-8 px-4 py-10 sm:px-6">
      <PageHeader eyebrow="News intelligence" title="Scam news from Bangladeshi publishers"
        description="Collected from permitted RSS feeds and publisher APIs, reviewed by moderators, and always linked to the original article. We show short summaries only." />
      <div className="flex flex-wrap gap-2">
        <form onSubmit={(e) => { e.preventDefault(); setSearch(q); setPage(1); }} className="relative min-w-60 flex-1">
          <Search className="pointer-events-none absolute left-3 top-3 size-4 text-muted" />
          <Input className="pl-9" placeholder="Search headlines" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search headlines" />
        </form>
        <Select value={category} onChange={(e) => { setCategory(e.target.value); setPage(1); }} className="w-auto" aria-label="Category">
          <option value="">All categories</option>{cats?.map((c) => <option key={c.slug} value={c.slug}>{c.name}</option>)}
        </Select>
      </div>
      {isError ? <ErrorState onRetry={refetch} /> : isLoading ? <div className="grid gap-3 md:grid-cols-2"><Skeleton className="h-48" /><Skeleton className="h-48" /></div>
        : !data?.results.length ? <EmptyState title="No reviewed news yet" body="When configured sources publish scam-related stories, they appear here after review." />
        : <div className="grid gap-3 md:grid-cols-2">{data.results.map((n) => <NewsCard key={n.id} n={n} />)}</div>}
      {data && (data.next || data.previous) && (
        <div className="flex justify-center gap-2">
          <Button variant="secondary" disabled={!data.previous} onClick={() => setPage((p) => p - 1)}>Previous</Button>
          <Button variant="secondary" disabled={!data.next} onClick={() => setPage((p) => p + 1)}>Next</Button>
        </div>
      )}
    </div>
  );
}
