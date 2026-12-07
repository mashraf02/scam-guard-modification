import { keepPreviousData, useInfiniteQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { useEffect, useState } from "react";
import { EmptyState, ErrorState, PageHeader } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input, Skeleton } from "@/components/ui/primitives";
import { api } from "@/lib/api";

type Row = { at: string; actor: string | null; action: string; target_type: string; target_id: string; meta: Record<string, unknown>; ip: string };
const PAGE = 50;

export default function Audit() {
  const [q, setQ] = useState("");
  const [term, setTerm] = useState("");
  useEffect(() => { const t = setTimeout(() => setTerm(q.trim()), 250); return () => clearTimeout(t); }, [q]);

  const { data, isLoading, isError, refetch, fetchNextPage, hasNextPage, isFetchingNextPage } = useInfiniteQuery({
    queryKey: ["audit", term],
    queryFn: ({ pageParam }) => api.get<{ count: number; results: Row[] }>("/admin/audit/", { params: { q: term || undefined, limit: PAGE, offset: pageParam } }).then((r) => r.data),
    initialPageParam: 0,
    getNextPageParam: (last, pages) => {
      const loaded = pages.reduce((n, p) => n + p.results.length, 0);
      return loaded < last.count ? loaded : undefined;
    },
    placeholderData: keepPreviousData,
  });
  const rows = data?.pages.flatMap((p) => p.results) ?? [];
  const count = data?.pages[0]?.count ?? 0;

  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Audit log" title="Who did what, and when" description="Moderation decisions, evidence access, configuration changes and publishing. The log is append-only." />
      <div className="panel flex flex-wrap items-center gap-3 p-3">
        <div className="relative min-w-0 flex-1">
          <Search className="absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted" aria-hidden />
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Filter by action, actor, target or IP" aria-label="Filter audit log" className="h-9 w-full pl-8" />
        </div>
        <p className="text-[12.5px] text-muted">{count} {count === 1 ? "entry" : "entries"}</p>
      </div>
      {isError ? <ErrorState message="We couldn't load the audit log." onRetry={() => refetch()} /> : isLoading ? <Skeleton className="h-96" /> : !rows.length ? (
        <EmptyState title={term ? "No matching entries" : "Nothing logged yet"} body={term ? "Try a different action, actor, target or IP." : "Moderation and configuration changes appear here as they happen."} />
      ) : (
        <>
          <div className="panel max-h-[70vh] overflow-auto">
            <table className="w-full min-w-[720px] text-left text-[13px]">
              <thead className="sticky top-0 z-10 border-b border-border bg-surface text-muted"><tr>{["When", "Who", "Action", "Target", "Details", "IP"].map((h) => <th key={h} className="px-3 py-2 font-medium">{h}</th>)}</tr></thead>
              <tbody className="divide-y divide-border">
                {rows.map((r, i) => (
                  <tr key={`${r.at}-${r.action}-${r.target_id}-${i}`}>
                    <td className="whitespace-nowrap px-3 py-2 text-muted">{new Date(r.at).toLocaleString("en-GB")}</td>
                    <td className="px-3 py-2">{r.actor || "system"}</td>
                    <td className="px-3 py-2 font-mono text-[12px]">{r.action}</td>
                    <td className="px-3 py-2 text-muted">{r.target_type}{r.target_id && <span className="font-mono text-[11px]"> {r.target_id.slice(0, 8)}</span>}</td>
                    <td className="max-w-xs truncate px-3 py-2 font-mono text-[11px] text-muted" title={JSON.stringify(r.meta)}>{Object.keys(r.meta).length ? JSON.stringify(r.meta) : ""}</td>
                    <td className="px-3 py-2 font-mono text-[11px] text-muted">{r.ip}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="flex items-center justify-between gap-3">
            <p className="text-[12.5px] text-muted">Showing {rows.length} of {count}</p>
            {hasNextPage && <Button size="sm" variant="secondary" loading={isFetchingNextPage} onClick={() => fetchNextPage()}>Load more</Button>}
          </div>
        </>
      )}
    </div>
  );
}
