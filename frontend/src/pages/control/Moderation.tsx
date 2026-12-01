import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink, FileImage, Lock } from "lucide-react";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { CategoryChip, EmptyState, PageHeader, StatusBadge } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Badge, Input, Segmented, Skeleton, Textarea } from "@/components/ui/primitives";
import { api, errorMessage } from "@/lib/api";
import { cn, timeAgo } from "@/lib/utils";
import { openEvidence } from "@/pages/MyReport";
import type { CategoryMini, Post, PrivateReport, Status } from "@/types/api";
import { useCounts } from "./ControlLayout";

type Item = {
  type: string; id: string; ref: string; title: string; excerpt: string; category: CategoryMini | null; status: string;
  pii_flags?: string[]; consent_publish?: boolean; has_evidence?: boolean; incident_code?: string | null; media_count?: number;
  author?: string; details?: string; target_id?: string; source_url?: string; is_scam_related?: boolean; created_at: string;
};
type Takedown = { id: number; name: string; email: string; content_url: string; reason: string; status: string; created_at: string };
const TYPES = ["reports", "posts", "flags", "news", "videos", "intelligence", "takedowns"] as const;
type QType = (typeof TYPES)[number];

function useAct(onDone: () => void) {
  const qc = useQueryClient();
  const [busy, setBusy] = useState("");
  async function act(kind: string, id: string, action: string, extra: Record<string, unknown> = {}) {
    setBusy(action);
    try {
      await api.post(`/admin/moderation/${kind}/${id}/`, { action, ...extra });
      toast.success("Saved");
      qc.invalidateQueries({ queryKey: ["mod-queue"] }); qc.invalidateQueries({ queryKey: ["mod-counts"] }); qc.invalidateQueries({ queryKey: ["mod-detail"] });
      onDone();
    } catch (e) { toast.error(errorMessage(e)); } finally { setBusy(""); }
  }
  return { act, busy };
}

function ReportPanel({ id, onDone }: { id: string; onDone: () => void }) {
  const { data: r } = useQuery({ queryKey: ["mod-detail", "report", id], queryFn: () => api.get<PrivateReport>(`/reports/${id}/`).then((x) => x.data) });
  const { data: similar } = useQuery({ queryKey: ["mod-detail", "similar", id], queryFn: () => api.get<{ score: number; id: string; code: string; title: string; status: string; incident_code: string | null }[]>(`/reports/${id}/similar/`).then((x) => x.data) });
  const [note, setNote] = useState("");
  const [summary, setSummary] = useState("");
  const [incident, setIncident] = useState("");
  const [loss, setLoss] = useState("");
  const { act, busy } = useAct(onDone);
  useEffect(() => { if (r) setSummary(r.public_summary); }, [r]);
  if (!r) return <Skeleton className="h-96" />;
  const a = (action: string, extra = {}) => act("report", id, action, { note, public_summary: summary, ...extra });
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2"><span className="font-mono text-sm">{r.code}</span><StatusBadge status={r.status} /><CategoryChip category={r.category} />
        {r.incident_code && <Badge>{r.incident_code}</Badge>}{!r.consent_publish && <Badge tone="warning">Private only</Badge>}</div>
      <h2 className="text-lg font-semibold">{r.title}</h2>
      <p className="whitespace-pre-line rounded-sg border border-border bg-background/40 p-3 text-sm">{r.description}</p>
      {r.pii_flags.length > 0 && <p className="text-[12.5px] text-warning">Personal data detected: {r.pii_flags.join(", ")}. Check the public summary.</p>}
      <dl className="grid grid-cols-2 gap-2 text-[13px]">
        <div><dt className="text-muted">Reporter</dt><dd>{r.reporter_name}</dd></div><div><dt className="text-muted">Channel</dt><dd>{r.channel_label}</dd></div>
        <div><dt className="text-muted">Location</dt><dd>{[r.district, r.division].filter(Boolean).join(", ") || "—"}</dd></div><div><dt className="text-muted">Amount (self-reported)</dt><dd>{r.amount_lost ?? "—"}</dd></div>
        {r.indicator && <div className="col-span-2"><dt className="flex items-center gap-1 text-muted"><Lock className="size-3" /> Indicator (private)</dt><dd className="break-all font-mono">{r.indicator}</dd></div>}
      </dl>
      {r.evidence.length > 0 && (
        <div className="space-y-1.5"><p className="text-[12.5px] text-muted">Evidence (access is audit-logged)</p>
          {r.evidence.map((e) => <button key={e.id} onClick={() => openEvidence(r.id, e.id)} className="panel-2 flex w-full items-center gap-2 px-3 py-2 text-left text-sm"><FileImage className="size-4 text-muted" /><span className="flex-1 truncate">{e.original_name}</span><span className="text-[11px] text-muted">scan: {e.scan_status}</span></button>)}
        </div>
      )}
      {r.consent_publish && <div className="space-y-1.5"><p className="text-[12.5px] text-muted">Public summary (redacted)</p><Textarea rows={4} value={summary} onChange={(e) => setSummary(e.target.value)} /></div>}
      {similar && similar.length > 0 && (
        <div className="space-y-1.5"><p className="text-[12.5px] text-muted">Possible duplicates</p>
          {similar.map((s) => <button key={s.id} onClick={() => setIncident(s.incident_code || "")} className="panel-2 flex w-full items-center gap-2 px-3 py-2 text-left text-[13px]"><span className="font-mono text-muted">{s.code}</span><span className="flex-1 truncate">{s.title}</span><span className="font-mono text-[11px]">{Math.round(s.score * 100)}%</span>{s.incident_code && <Badge>{s.incident_code}</Badge>}</button>)}
        </div>
      )}
      <div className="flex gap-2"><Input placeholder="Incident code or leave blank for new" value={incident} onChange={(e) => setIncident(e.target.value)} className="font-mono" />
        <Button variant="secondary" loading={busy === "link_incident"} onClick={() => a("link_incident", { incident: incident || "new" })}>Group</Button></div>
      <Textarea rows={2} placeholder="Note to the reporter (optional)" value={note} onChange={(e) => setNote(e.target.value)} />
      <div className="flex flex-wrap gap-2">
        <Button size="sm" variant="secondary" loading={busy === "review"} onClick={() => a("review")}>Start review</Button>
        <Button size="sm" loading={busy === "approve"} onClick={() => a("approve")}>Approve as community report</Button>
        <Button size="sm" variant="danger" loading={busy === "reject"} onClick={() => a("reject")}>Reject</Button>
        <Button size="sm" variant="outline" loading={busy === "dispute"} onClick={() => a("dispute")}>Dispute</Button>
        <Button size="sm" variant="ghost" loading={busy === "archive"} onClick={() => a("archive")}>Archive</Button>
      </div>
      <div className="flex items-center gap-2 rounded-sg border border-border p-3">
        <Input placeholder="Confirmed loss ৳ (optional)" value={loss} onChange={(e) => setLoss(e.target.value)} className="h-8" />
        <Button size="sm" variant="secondary" loading={busy === "verify"} onClick={() => a("verify", { confirmed_loss: loss })}>Verify</Button>
      </div>
      <p className="text-[12px] text-muted">Verify only when evidence meets ScamGuard's documented criteria. Verified is not a court finding.</p>
    </div>
  );
}

function PostPanel({ id, onDone }: { id: string; onDone: () => void }) {
  const { data: p } = useQuery({ queryKey: ["mod-detail", "post", id], queryFn: () => api.get<Post>(`/posts/${id}/`).then((x) => x.data) });
  const [note, setNote] = useState("");
  const { act, busy } = useAct(onDone);
  if (!p) return <Skeleton className="h-96" />;
  const a = (action: string) => act("post", id, action, { note });
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2"><Badge>{p.kind}</Badge><StatusBadge status={p.status} /><CategoryChip category={p.category_detail} />{p.is_anonymous && <Badge tone="secondary">Anonymous</Badge>}</div>
      {p.title && <h2 className="text-lg font-semibold">{p.title}</h2>}
      <p className="whitespace-pre-line text-sm">{p.body}</p>
      {p.pii_flags && p.pii_flags.length > 0 && <p className="text-[12.5px] text-warning">Personal data detected: {p.pii_flags.join(", ")}. It's masked publicly; use Redact to remove it from the stored text.</p>}
      {p.media.length > 0 && <div className="grid grid-cols-2 gap-2">{p.media.map((m) => m.kind === "image" ? <img key={m.id} src={m.url} alt="" className="rounded-sg border border-border" /> : <video key={m.id} src={m.url} controls className="rounded-sg" />)}</div>}
      {p.external_url && <a href={p.external_url} target="_blank" rel="noreferrer" className="block truncate text-sm text-primary">{p.external_url}</a>}
      <Textarea rows={2} placeholder="Note to the author (optional)" value={note} onChange={(e) => setNote(e.target.value)} />
      <div className="flex flex-wrap gap-2">
        <Button size="sm" loading={busy === "approve"} onClick={() => a("approve")}>Approve</Button>
        <Button size="sm" variant="secondary" loading={busy === "redact"} onClick={() => a("redact")}>Redact personal data</Button>
        <Button size="sm" variant="secondary" loading={busy === "verify"} onClick={() => a("verify")}>Verify</Button>
        <Button size="sm" variant="danger" loading={busy === "reject"} onClick={() => a("reject")}>Reject</Button>
        <Button size="sm" variant="outline" loading={busy === "dispute"} onClick={() => a("dispute")}>Dispute</Button>
        <Button size="sm" variant="ghost" loading={busy === "archive"} onClick={() => a("archive")}>Archive</Button>
      </div>
    </div>
  );
}

function ReviewPanel({ item, onDone }: { item: Item; onDone: () => void }) {
  const [summary, setSummary] = useState(item.excerpt.replace(/…$/, ""));
  const { act, busy } = useAct(onDone);
  const kind = item.type;
  if (item.type === "flag") {
    return (
      <div className="space-y-4">
        <Badge tone="danger">{item.title}</Badge><p className="text-sm">{item.excerpt}</p>{item.details && <p className="text-sm text-muted">“{item.details}”</p>}
        <div className="flex gap-2"><Button size="sm" variant="danger" loading={busy === "hide_target"} onClick={() => act("flag", item.id, "hide_target")}>Remove the {item.ref}</Button>
          <Button size="sm" variant="secondary" loading={busy === "dismiss"} onClick={() => act("flag", item.id, "dismiss")}>Dismiss flag</Button></div>
      </div>
    );
  }
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2"><Badge>{item.ref}</Badge><CategoryChip category={item.category} />{!item.is_scam_related && <Badge tone="warning">May not be scam-related</Badge>}</div>
      <h2 className="text-lg font-semibold">{item.title}</h2>
      {item.source_url && <a href={item.source_url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-sm text-primary">Check the original source <ExternalLink className="size-3.5" /></a>}
      <div className="space-y-1.5"><p className="text-[12.5px] text-muted">Summary shown publicly. Edit anything the source doesn't support.</p><Textarea rows={5} value={summary} onChange={(e) => setSummary(e.target.value)} /></div>
      <div className="flex gap-2"><Button size="sm" loading={busy === "approve"} onClick={() => act(kind, item.id, "approve", { summary })}>Approve and publish</Button>
        <Button size="sm" variant="danger" loading={busy === "reject"} onClick={() => act(kind, item.id, "reject")}>Reject</Button></div>
    </div>
  );
}

function Takedowns() {
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["takedowns"], queryFn: () => api.get<{ results: Takedown[] }>("/takedown/").then((r) => r.data) });
  async function update(id: number, status: string) {
    await api.patch(`/takedown/${id}/`, { status }); qc.invalidateQueries({ queryKey: ["takedowns"] }); qc.invalidateQueries({ queryKey: ["mod-counts"] }); toast.success("Updated");
  }
  if (!data?.results.length) return <EmptyState title="No removal requests" />;
  return (
    <div className="panel divide-y divide-border">
      {data.results.map((t) => (
        <div key={t.id} className="space-y-2 p-4 text-sm">
          <div className="flex flex-wrap items-center gap-2"><span className="font-medium">{t.name}</span><span className="text-muted">{t.email}</span><Badge tone={t.status === "open" ? "warning" : "neutral"}>{t.status}</Badge><span className="ml-auto text-[12px] text-muted">{timeAgo(t.created_at)}</span></div>
          <a href={t.content_url} target="_blank" rel="noreferrer" className="block truncate text-primary">{t.content_url}</a>
          <p className="text-muted">{t.reason}</p>
          {t.status === "open" && <div className="flex gap-2"><Button size="sm" onClick={() => update(t.id, "accepted")}>Accept</Button><Button size="sm" variant="secondary" onClick={() => update(t.id, "declined")}>Decline</Button></div>}
        </div>
      ))}
    </div>
  );
}

export default function Moderation() {
  const [sp, setSp] = useSearchParams();
  const type = (sp.get("type") as QType) || "reports";
  const [selected, setSelected] = useState<Item | null>(null);
  const { data: counts } = useCounts();
  const { data, isLoading } = useQuery({ queryKey: ["mod-queue", type], enabled: type !== "takedowns",
    queryFn: () => api.get<Item[]>("/admin/moderation/queue/", { params: { type } }).then((r) => r.data) });
  useEffect(() => setSelected(null), [type]);
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Moderation" title="Review queue" description="Check the source and privacy before anything becomes public. Every action is recorded in the audit log." />
      <Segmented label="Queue" value={type} onChange={(v) => setSp({ type: v })} className="flex-wrap"
        options={TYPES.map((t) => ({ value: t, label: `${t[0].toUpperCase() + t.slice(1)}${counts?.[t] ? ` · ${counts[t]}` : ""}` }))} />
      {type === "takedowns" ? <Takedowns /> : (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.25fr)]">
          <div className="space-y-2">
            {isLoading ? <Skeleton className="h-64" /> : !data?.length ? <EmptyState title="Queue is clear" body="Nothing waiting here." /> : data.map((it) => (
              <button key={it.id} onClick={() => setSelected(it)} className={cn("panel block w-full space-y-1.5 p-3.5 text-left hover:border-primary/40", selected?.id === it.id && "border-primary/60")}>
                <div className="flex items-center gap-2 text-[12px] text-muted"><span className="font-mono">{it.ref}</span><span>· {timeAgo(it.created_at)}</span>
                  {["submitted", "under_review", "community_reported", "verified", "disputed"].includes(it.status) && <span className="ml-auto"><StatusBadge status={it.status as Status} /></span>}</div>
                <p className="line-clamp-1 font-medium">{it.title}</p>
                <p className="line-clamp-2 text-[13px] text-muted">{it.excerpt}</p>
                <div className="flex flex-wrap gap-1.5">{it.pii_flags?.length ? <Badge tone="warning">PII</Badge> : null}{it.has_evidence && <Badge>Evidence</Badge>}{it.media_count ? <Badge>{it.media_count} media</Badge> : null}{it.consent_publish === false && <Badge>Private</Badge>}</div>
              </button>
            ))}
          </div>
          <div className="panel p-5 lg:sticky lg:top-6 lg:self-start">
            {!selected ? <p className="text-sm text-muted">Select an item to review.</p>
              : selected.type === "report" ? <ReportPanel key={selected.id} id={selected.id} onDone={() => setSelected(null)} />
              : selected.type === "post" ? <PostPanel key={selected.id} id={selected.id} onDone={() => setSelected(null)} />
              : <ReviewPanel key={selected.id} item={selected} onDone={() => setSelected(null)} />}
          </div>
        </div>
      )}
    </div>
  );
}
