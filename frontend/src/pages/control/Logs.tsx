import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { EmptyState, PageHeader } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Badge, Segmented, Select, Skeleton } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { timeAgo } from "@/lib/utils";
import type { Paginated } from "@/types/api";

type Task = { id: number; connector_name: string; started_at: string; finished_at: string | null; status: string; triggered_by: string;
  fetched: number; irrelevant: number; duplicates: number; created: number; published: number; held: number; requests: number; failed_requests: number; message: string };
const TONE: Record<string, "primary" | "danger" | "warning" | "neutral"> = { success: "primary", partial: "warning", failed: "danger", rate_limited: "warning", pending_configuration: "neutral", running: "neutral" };

export default function Logs() {
  const [status, setStatus] = useState("");
  const [connector, setConnector] = useState("");
  const [size, setSize] = useState("25");
  const [page, setPage] = useState(1);
  const { data: connectors } = useQuery({ queryKey: ["connectors"], queryFn: () => api.get<{ id: number; name: string }[]>("/admin/connectors/").then((r) => r.data), staleTime: 5 * 60_000 });
  const { data, isLoading } = useQuery({ queryKey: ["collector-tasks", status, connector, size, page], placeholderData: keepPreviousData, refetchInterval: 30_000,
    queryFn: () => api.get<Paginated<Task>>("/admin/collector-tasks/", { params: { status: status || undefined, connector: connector || undefined, page, page_size: Number(size) } }).then((r) => r.data) });
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Collection" title="Collection logs" description="Every connector run: what was fetched, dropped as irrelevant, merged as duplicate, saved and published." />
      <div className="flex flex-wrap items-center gap-3">
        <Segmented label="Status" value={status} onChange={(v) => { setStatus(v); setPage(1); }} options={[{ value: "", label: "All runs" }, { value: "failed", label: "Failed" },
          { value: "rate_limited", label: "Rate limited" }, { value: "pending_configuration", label: "Pending config" }, { value: "success,partial", label: "Successful" }]} />
        <Select value={connector} onChange={(e) => { setConnector(e.target.value); setPage(1); }} aria-label="Connector" className="h-9 w-auto max-w-60">
          <option value="">All connectors</option>
          {connectors?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </Select>
        <div className="ml-auto flex items-center gap-2">
          <span className="text-[12.5px] text-muted">Per page</span>
          <Segmented label="Per page" value={size} onChange={(v) => { setSize(v); setPage(1); }} options={[{ value: "25", label: "25" }, { value: "50", label: "50" }]} />
        </div>
      </div>
      {isLoading ? <Skeleton className="h-96" /> : !data?.results.length ? (
        <EmptyState title="No runs match these filters" body="Runs appear here the first time a connector executes." />
      ) : (
        <div className="panel max-h-[70vh] overflow-auto">
          <table className="w-full min-w-[900px] text-sm">
            <thead className="sticky top-0 z-10 border-b border-border bg-surface text-left text-[12px] text-muted"><tr>{["When", "Connector", "Status", "Fetched", "Irrelevant", "Duplicates", "Saved", "Published", "Held", "Requests", "Message"].map((h) => <th key={h} className="px-3 py-2.5 font-medium">{h}</th>)}</tr></thead>
            <tbody className="divide-y divide-border font-mono text-[12.5px]">
              {data.results.map((t) => (
                <tr key={t.id}>
                  <td className="px-3 py-2 font-sans text-muted" title={t.started_at}>{timeAgo(t.started_at)}</td>
                  <td className="px-3 py-2 font-sans">{t.connector_name}<span className="ml-1 text-muted">({t.triggered_by})</span></td>
                  <td className="px-3 py-2"><Badge tone={TONE[t.status]}>{t.status.replace("_", " ")}</Badge></td>
                  {[t.fetched, t.irrelevant, t.duplicates, t.created, t.published, t.held].map((n, i) => <td key={i} className="px-3 py-2">{n}</td>)}
                  <td className="px-3 py-2">{t.requests}{t.failed_requests ? <span className="text-danger"> ({t.failed_requests} failed)</span> : ""}</td>
                  <td className="max-w-xs truncate px-3 py-2 font-sans text-muted" title={t.message}>{t.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data && (data.next || data.previous) && <div className="flex items-center justify-center gap-3">
        <Button size="sm" variant="secondary" disabled={!data.previous} onClick={() => setPage((p) => p - 1)}>Previous</Button>
        <span className="text-[12.5px] text-muted">{data.count} runs</span>
        <Button size="sm" variant="secondary" disabled={!data.next} onClick={() => setPage((p) => p + 1)}>Next</Button></div>}
    </div>
  );
}
