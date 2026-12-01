import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { PageHeader } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Badge, Segmented, Skeleton } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { timeAgo } from "@/lib/utils";
import type { Paginated } from "@/types/api";

type Task = { id: number; connector_name: string; started_at: string; finished_at: string | null; status: string; triggered_by: string;
  fetched: number; irrelevant: number; duplicates: number; created: number; published: number; held: number; requests: number; failed_requests: number; message: string };
const TONE: Record<string, "primary" | "danger" | "warning" | "neutral"> = { success: "primary", partial: "warning", failed: "danger", rate_limited: "warning", pending_configuration: "neutral", running: "neutral" };

export default function Logs() {
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const { data, isLoading } = useQuery({ queryKey: ["collector-tasks", status, page], placeholderData: keepPreviousData, refetchInterval: 30_000,
    queryFn: () => api.get<Paginated<Task>>("/admin/collector-tasks/", { params: { status: status || undefined, page } }).then((r) => r.data) });
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Collection" title="Collection logs" description="Every connector run: what was fetched, dropped as irrelevant, merged as duplicate, saved and published." />
      <Segmented label="Status" value={status} onChange={(v) => { setStatus(v); setPage(1); }} options={[{ value: "", label: "All runs" }, { value: "failed", label: "Failed" },
        { value: "rate_limited", label: "Rate limited" }, { value: "pending_configuration", label: "Pending config" }, { value: "success,partial", label: "Successful" }]} />
      {isLoading ? <Skeleton className="h-96" /> : (
        <div className="panel overflow-x-auto">
          <table className="w-full min-w-[900px] text-sm">
            <thead className="border-b border-border text-left text-[12px] text-muted"><tr>{["When", "Connector", "Status", "Fetched", "Irrelevant", "Duplicates", "Saved", "Published", "Held", "Requests", "Message"].map((h) => <th key={h} className="px-3 py-2.5 font-medium">{h}</th>)}</tr></thead>
            <tbody className="divide-y divide-border font-mono text-[12.5px]">
              {data?.results.map((t) => (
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
      {data && (data.next || data.previous) && <div className="flex justify-center gap-2">
        <Button size="sm" variant="secondary" disabled={!data.previous} onClick={() => setPage((p) => p - 1)}>Previous</Button>
        <Button size="sm" variant="secondary" disabled={!data.next} onClick={() => setPage((p) => p + 1)}>Next</Button></div>}
    </div>
  );
}
