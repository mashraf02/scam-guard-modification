import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, ExternalLink, RefreshCw, Trash2, X } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { CategoryChip, EmptyState, PageHeader } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Badge, Input, Segmented, Select, Skeleton, Textarea } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { timeAgo } from "@/lib/utils";
import { useCategories } from "@/services/queries";
import type { CategoryMini, Paginated } from "@/types/api";

type Sub = {
  id: string; code: string; url: string; platform: string; description: string; category: CategoryMini | null; suggested_category: CategoryMini | null;
  relevance: number; language: string; metadata: { title?: string; author?: string; thumbnail?: string; note?: string; provider?: string; description?: string };
  metadata_status: string; url_signals: { label: string; severity: string }[]; status: string; submission_count: number; created_at: string;
  contact_email: string; submitter_name: string | null; moderator_note: string;
};
const META_TONE: Record<string, "primary" | "neutral" | "warning" | "danger"> = { ok: "primary", pending: "neutral", unavailable: "warning", blocked: "warning", failed: "danger" };

function Row({ s }: { s: Sub }) {
  const qc = useQueryClient();
  const { data: cats } = useCategories();
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState(s.metadata.title || s.description.split("\n")[0].slice(0, 140));
  const [summary, setSummary] = useState(s.description);
  const [cat, setCat] = useState(s.category?.slug || s.suggested_category?.slug || "");
  const [note, setNote] = useState("");
  const act = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post(`/admin/submissions/${s.id}/act/`, body),
    onSuccess: (_, b) => { toast.success(`Submission ${b.action}d`.replace("ed d", "ed")); qc.invalidateQueries({ queryKey: ["submissions"] }); },
  });
  return (
    <li className="panel space-y-3 p-5">
      <div className="flex flex-wrap items-center gap-2 text-[12px] text-muted">
        <span className="font-mono">{s.code}</span><Badge>{s.platform}</Badge><Badge tone={META_TONE[s.metadata_status]} title={s.metadata.note}>preview: {s.metadata_status}</Badge>
        {s.submission_count > 1 && <Badge tone="secondary">{s.submission_count} people reported this</Badge>}
        <span>{timeAgo(s.created_at)} · {s.submitter_name ?? "guest"}{s.contact_email ? " · has email" : ""}</span>
        <a href={s.url} target="_blank" rel="noopener noreferrer nofollow" className="ml-auto inline-flex items-center gap-1 text-primary">Open link <ExternalLink className="size-3" /></a>
      </div>
      <p className="break-all font-mono text-[12.5px]">{s.url}</p>
      {s.metadata.title && <p className="text-sm"><b>{s.metadata.provider ?? "Preview"}:</b> {s.metadata.title}{s.metadata.author ? ` · ${s.metadata.author}` : ""}</p>}
      <p className="whitespace-pre-line text-sm">{s.description}</p>
      <div className="flex flex-wrap items-center gap-2 text-[12px] text-muted">
        {s.category && <>Submitter chose <CategoryChip category={s.category} /></>}
        {s.suggested_category && <>Model suggests <CategoryChip category={s.suggested_category} /> ({Math.round(s.relevance * 100)}% scam-related)</>}
        {s.url_signals.map((x) => <Badge key={x.label} tone={x.severity === "high" ? "danger" : "warning"}>{x.label}</Badge>)}
      </div>
      {["pending", "under_review"].includes(s.status) ? (
        <>
          <div className="flex flex-wrap gap-1.5 border-t border-border pt-3">
            <Button size="sm" onClick={() => setOpen(!open)}><Check />Review & publish</Button>
            <Button size="sm" variant="ghost" onClick={() => act.mutate({ action: "reject", not_scam: true, note })}><X />Not a scam</Button>
            <Button size="sm" variant="ghost" onClick={() => act.mutate({ action: "reject", note })}>Reject</Button>
            <Button size="sm" variant="ghost" onClick={() => act.mutate({ action: "spam" })}><Trash2 />Spam</Button>
            <Button size="sm" variant="ghost" onClick={() => act.mutate({ action: "reprocess" })}><RefreshCw />Refetch preview</Button>
          </div>
          {open && (
            <div className="space-y-2 rounded-sg bg-surface-2 p-4">
              <p className="text-[12.5px] text-muted">Published as “Community report · reviewed”. Phone numbers, emails and account numbers are removed automatically; check names of private people yourself.</p>
              <Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Public title" />
              <Textarea rows={4} value={summary} onChange={(e) => setSummary(e.target.value)} />
              <div className="flex flex-wrap gap-2">
                <Select value={cat} onChange={(e) => setCat(e.target.value)} className="h-9 w-auto">{cats?.map((c) => <option key={c.slug} value={c.slug}>{c.name}</option>)}</Select>
                <Input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Internal note (optional)" className="h-9 flex-1" />
                <Button size="sm" loading={act.isPending} onClick={() => act.mutate({ action: "approve", title, summary, category: cat, note })}>Publish</Button>
              </div>
            </div>
          )}
        </>
      ) : <p className="text-[12.5px] text-muted">Status: {s.status}{s.moderator_note ? ` · ${s.moderator_note}` : ""}</p>}
    </li>
  );
}

export default function Submissions() {
  const [status, setStatus] = useState("open");
  const [page, setPage] = useState(1);
  const { data, isLoading } = useQuery({ queryKey: ["submissions", status, page], placeholderData: keepPreviousData,
    queryFn: () => api.get<Paginated<Sub>>("/admin/submissions/", { params: { status, page } }).then((r) => r.data) });
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Moderation" title="Submitted links" description="Posts and websites reported by the public. Nothing here is public until you publish it. Most-reported links come first." />
      <Segmented label="Status" value={status} onChange={(v) => { setStatus(v); setPage(1); }}
        options={[{ value: "open", label: "Waiting" }, { value: "approved", label: "Published" }, { value: "rejected", label: "Rejected" }, { value: "spam", label: "Spam" }, { value: "all", label: "All" }]} />
      {isLoading ? <Skeleton className="h-96" /> : !data?.results.length ? <EmptyState title="No submissions here" /> : (
        <ul className="space-y-3">{data.results.map((s) => <Row key={s.id} s={s} />)}</ul>
      )}
      {data && (data.next || data.previous) && <div className="flex justify-center gap-2">
        <Button size="sm" variant="secondary" disabled={!data.previous} onClick={() => setPage((p) => p - 1)}>Previous</Button>
        <Button size="sm" variant="secondary" disabled={!data.next} onClick={() => setPage((p) => p + 1)}>Next</Button></div>}
    </div>
  );
}
