import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Copy, ExternalLink, Pencil, ShieldCheck, Tag, Trash2, X } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { CategoryChip, EmptyState, PageHeader } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Badge, Input, Segmented, Select, Skeleton, Textarea } from "@/components/ui/primitives";
import { LabelBadge, SourceLine } from "@/features/feed/FeedCard";
import { api } from "@/lib/api";
import { useCategories } from "@/services/queries";
import type { FeedItem, Paginated } from "@/types/api";

type ReviewItem = FeedItem & { publication_status: string; original_description: string; connector_name: string; trust_tier: string; top_categories: { slug: string; p: number }[] };
const STATUS = [{ value: "held", label: "Held" }, { value: "ai_detected", label: "AI detected" }, { value: "published", label: "Published" }, { value: "rejected", label: "Rejected" }, { value: "all", label: "All" }];

function Item({ it }: { it: ReviewItem }) {
  const qc = useQueryClient();
  const { data: cats } = useCategories();
  const [mode, setMode] = useState<"" | "edit" | "verify" | "cat" | "dup">("");
  const [summary, setSummary] = useState(it.summary);
  const [title, setTitle] = useState(it.title);
  const [evidence, setEvidence] = useState("");
  const [cat, setCat] = useState(it.category?.slug ?? "");
  const [dup, setDup] = useState("");
  const act = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post(`/admin/review/${it.id}/act/`, body),
    onSuccess: (_, b) => { toast.success(`Done: ${String(b.action).replace("_", " ")}`); setMode(""); qc.invalidateQueries({ queryKey: ["review"] }); },
    onError: (e: unknown) => toast.error(JSON.stringify((e as { response?: { data?: unknown } }).response?.data ?? "Failed")),
  });
  return (
    <li className="panel space-y-3 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <SourceLine item={it} />
        <div className="flex flex-wrap items-center gap-1.5"><Badge>{it.publication_status}</Badge><LabelBadge item={it} /><Badge title="Relevance (is it about a scam?)">rel {Math.round(it.relevance * 100)}%</Badge><Badge title="Category confidence">cat {Math.round(it.confidence * 100)}%</Badge></div>
      </div>
      <h3 className="font-display text-[17px] font-semibold leading-snug">{it.title}</h3>
      {it.summary && <p className="text-sm text-muted">{it.summary}</p>}
      <div className="flex flex-wrap items-center gap-2 text-[12px] text-muted">
        <CategoryChip category={it.category} />
        {it.top_categories.slice(1).map((t) => <span key={t.slug}>{t.slug} {Math.round(t.p * 100)}%</span>)}
        <span>· {it.connector_name} ({it.trust_tier})</span>
        <a href={it.url} target="_blank" rel="noopener noreferrer" className="ml-auto inline-flex items-center gap-1 text-primary">Open source <ExternalLink className="size-3" /></a>
      </div>
      <div className="flex flex-wrap gap-1.5 border-t border-border pt-3">
        {it.publication_status !== "published" && <Button size="sm" onClick={() => act.mutate({ action: it.publication_status === "held" || it.publication_status === "pending" ? "approve" : "restore" })}><Check />Publish</Button>}
        {it.publication_status === "published" && it.label === "ai_detected" && <Button size="sm" onClick={() => act.mutate({ action: "approve" })}><Check />Confirm</Button>}
        <Button size="sm" variant="secondary" onClick={() => setMode(mode === "verify" ? "" : "verify")}><ShieldCheck />Verify</Button>
        <Button size="sm" variant="secondary" onClick={() => setMode(mode === "cat" ? "" : "cat")}><Tag />Recategorize</Button>
        <Button size="sm" variant="secondary" onClick={() => setMode(mode === "edit" ? "" : "edit")}><Pencil />Edit summary</Button>
        <Button size="sm" variant="secondary" onClick={() => setMode(mode === "dup" ? "" : "dup")}><Copy />Duplicate</Button>
        <Button size="sm" variant="ghost" onClick={() => act.mutate({ action: "reject", not_scam: true })} title="Reject and teach the classifier this isn't a scam"><X />Not a scam</Button>
        <Button size="sm" variant="ghost" onClick={() => act.mutate({ action: "remove" })}><Trash2 />Remove</Button>
      </div>
      {mode === "edit" && <div className="space-y-2"><Input value={title} onChange={(e) => setTitle(e.target.value)} /><Textarea rows={3} value={summary} onChange={(e) => setSummary(e.target.value)} />
        <Button size="sm" onClick={() => act.mutate({ action: "edit_summary", summary, title })}>Save text</Button></div>}
      {mode === "verify" && <div className="space-y-2"><Textarea rows={2} value={evidence} onChange={(e) => setEvidence(e.target.value)} placeholder="Evidence links or references, one per line (official notice, police statement, court document…)" />
        <Button size="sm" disabled={!evidence.trim()} onClick={() => act.mutate({ action: "verify", evidence: evidence.split("\n").map((x) => x.trim()).filter(Boolean) })}>Mark verified</Button></div>}
      {mode === "cat" && <div className="flex gap-2"><Select value={cat} onChange={(e) => setCat(e.target.value)} className="h-9">{cats?.map((c) => <option key={c.slug} value={c.slug}>{c.name}</option>)}</Select>
        <Button size="sm" onClick={() => act.mutate({ action: "recategorize", category: cat })}>Save & teach classifier</Button></div>}
      {mode === "dup" && <div className="flex gap-2"><Input value={dup} onChange={(e) => setDup(e.target.value)} placeholder="ID of the item to keep" className="h-9 font-mono" />
        <Button size="sm" disabled={!dup.trim()} onClick={() => act.mutate({ action: "mark_duplicate", duplicate_of: dup.trim() })}>Merge into it</Button></div>}
      <p className="font-mono text-[10.5px] text-muted">ID {it.id}</p>
    </li>
  );
}

export default function Review() {
  const [status, setStatus] = useState("held");
  const [page, setPage] = useState(1);
  const { data, isLoading } = useQuery({
    queryKey: ["review", status, page], placeholderData: keepPreviousData,
    queryFn: () => api.get<Paginated<ReviewItem>>("/admin/review/", { params: { status, page } }).then((r) => r.data),
  });
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Moderation" title="AI review queue" description="Check what the classifier decided. Corrections (recategorize, not a scam) become training examples for the next retrain." />
      <Segmented label="Status" value={status} onChange={(v) => { setStatus(v); setPage(1); }} options={STATUS} />
      {isLoading ? <Skeleton className="h-96" /> : !data?.results.length ? <EmptyState title="Nothing waiting here" /> : (
        <ul className="space-y-3">{data.results.map((it) => <Item key={it.id} it={it} />)}</ul>
      )}
      {data && (data.next || data.previous) && <div className="flex justify-center gap-2">
        <Button size="sm" variant="secondary" disabled={!data.previous} onClick={() => setPage((p) => p - 1)}>Previous</Button>
        <Button size="sm" variant="secondary" disabled={!data.next} onClick={() => setPage((p) => p + 1)}>Next</Button></div>}
    </div>
  );
}
