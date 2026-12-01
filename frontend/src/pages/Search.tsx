import { useQuery } from "@tanstack/react-query";
import { ExternalLink, Search as SearchIcon } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { EmptyState } from "@/components/common";
import { Input, Skeleton } from "@/components/ui/primitives";
import { api } from "@/lib/api";

type Hit = { title: string; subtitle: string; url: string; external?: boolean };
const GROUPS: Record<string, string> = { categories: "Scam categories", intelligence: "Intelligence briefs", guides: "Guides", recovery: "Recovery", posts: "Community posts", news: "News", videos: "Videos" };

export default function SearchPage() {
  const [sp, setSp] = useSearchParams();
  const q = sp.get("q") || "";
  const [input, setInput] = useState(q);
  useEffect(() => setInput(q), [q]);
  const { data, isFetching } = useQuery({
    queryKey: ["search", q], enabled: q.length >= 2,
    queryFn: () => api.get<{ results: Record<string, Hit[]> }>("/search/", { params: { q } }).then((r) => r.data),
  });
  const groups = Object.entries(data?.results || {}).filter(([, v]) => v.length);
  return (
    <div className="mx-auto max-w-3xl space-y-8 px-4 py-10 sm:px-6">
      <form onSubmit={(e) => { e.preventDefault(); setSp(input.trim() ? { q: input.trim() } : {}); }} className="relative">
        <SearchIcon className="pointer-events-none absolute left-4 top-3.5 size-5 text-muted" />
        <Input autoFocus value={input} onChange={(e) => setInput(e.target.value)} placeholder="Search scams, guides, reports and news"
          className="h-12 rounded-sg-lg pl-12 text-base" aria-label="Search" />
      </form>
      {q.length < 2 ? <p className="text-center text-sm text-muted">Try "OTP", "বিকাশ", "job", "Facebook hacked" or "molom party".</p>
        : isFetching && !data ? <Skeleton className="h-64" />
        : groups.length === 0 ? <EmptyState title={`No results for "${q}"`} body="Check the spelling, or try a broader word." />
        : groups.map(([k, hits]) => (
          <section key={k}>
            <h2 className="eyebrow mb-2">{GROUPS[k] || k}</h2>
            <ul className="divide-y divide-border rounded-sg border border-border bg-surface">
              {hits.map((h) => (
                <li key={h.url}>
                  {h.external ? (
                    <a href={h.url} target="_blank" rel="noopener noreferrer" className="flex items-start justify-between gap-3 p-4 hover:bg-surface-2/50">
                      <span><span className="block font-medium">{h.title}</span><span className="block text-[13px] text-muted">{h.subtitle}</span></span><ExternalLink className="mt-1 size-4 shrink-0 text-muted" />
                    </a>
                  ) : (
                    <Link to={h.url} className="block p-4 hover:bg-surface-2/50"><span className="block font-medium">{h.title}</span><span className="line-clamp-1 block text-[13px] text-muted">{h.subtitle}</span></Link>
                  )}
                </li>
              ))}
            </ul>
          </section>
        ))}
    </div>
  );
}
