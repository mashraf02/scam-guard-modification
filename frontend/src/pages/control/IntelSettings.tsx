import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, Brain, Database, Plus, Timer, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Badge, Field, Input, Select, Skeleton, Switch } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { timeAgo } from "@/lib/utils";
import { useCategories } from "@/services/queries";
import type { Paginated } from "@/types/api";

type Policy = { auto_publish_enabled: boolean; min_relevance_trusted: number; min_relevance_ai: number; min_relevance_store: number; bangladesh_only: boolean; updated_at: string };
type Health = { ok: boolean; database: { ok: boolean; engine?: string }; cache: { ok: boolean; backend?: string }; scheduler: { ok: boolean; last_beat: number | null; eager_mode: boolean };
  connectors: { by_status: Record<string, number>; need_attention: number }; last_24h: Record<string, number | null>; review_queue: { held: number; ai_detected_unreviewed: number };
  quotas: { connector: string; used: number; limit?: number; unit?: string }[] };
type Keyword = { id: number; category: string; term: string; language: string; weight: number; is_active: boolean };

function Policy() {
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["policy"], queryFn: () => api.get<Policy>("/admin/publishing-policy/").then((r) => r.data) });
  const [p, setP] = useState<Policy | null>(null);
  useEffect(() => { if (data) setP(data); }, [data]);
  const save = useMutation({ mutationFn: () => api.patch("/admin/publishing-policy/", p), onSuccess: () => { toast.success("Policy saved"); qc.invalidateQueries({ queryKey: ["policy"] }); } });
  if (!p) return <Skeleton className="h-60" />;
  const num = (k: keyof Policy, label: string, hint: string) => (
    <Field label={label} hint={hint}><Input type="number" step="0.05" min={0} max={1} value={p[k] as number} onChange={(e) => setP({ ...p, [k]: +e.target.value })} /></Field>
  );
  return (
    <section className="panel space-y-4 p-5">
      <h2 className="font-semibold">Publishing rules</h2>
      <div className="flex items-center justify-between"><span className="text-sm">Auto-publish (rules A and B)</span><Switch checked={p.auto_publish_enabled} onChange={(v) => setP({ ...p, auto_publish_enabled: v })} label="Auto-publish" /></div>
      <div className="flex items-center justify-between"><span className="text-sm">Hold items not related to Bangladesh</span><Switch checked={p.bangladesh_only} onChange={(v) => setP({ ...p, bangladesh_only: v })} label="Bangladesh only" /></div>
      <div className="grid gap-3 sm:grid-cols-3">
        {num("min_relevance_trusted", "Rule A threshold", "Official / established sources")}
        {num("min_relevance_ai", "Rule B threshold", "Community sources, labelled AI detected")}
        {num("min_relevance_store", "Discard below", "Treated as irrelevant")}
      </div>
      <Button onClick={() => save.mutate()} loading={save.isPending}>Save policy</Button>
    </section>
  );
}

function Classifier() {
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["classifier"], queryFn: () => api.get("/admin/classifier/").then((r) => r.data) });
  const retrain = useMutation({ mutationFn: () => api.post("/admin/classifier/").then((r) => r.data), onSuccess: () => { toast.success("Classifier retrained"); qc.invalidateQueries({ queryKey: ["classifier"] }); } });
  return (
    <section className="panel space-y-3 p-5">
      <h2 className="flex items-center gap-2 font-semibold"><Brain className="size-4 text-primary" />Classifier</h2>
      {!data ? <Skeleton className="h-24" /> : <dl className="grid grid-cols-2 gap-2 text-sm">
        <dt className="text-muted">Version</dt><dd className="font-mono">{data.version}</dd>
        <dt className="text-muted">Trained</dt><dd>{timeAgo(data.trained_at)}</dd>
        <dt className="text-muted">Examples</dt><dd>{data.metrics?.examples} ({data.admin_examples} from moderators)</dd>
        <dt className="text-muted">Relevance accuracy (CV)</dt><dd>{data.metrics?.relevance_cv_accuracy ?? "—"}</dd>
        <dt className="text-muted">LLM refinement</dt><dd>{data.llm_provider}</dd></dl>}
      <Button variant="secondary" loading={retrain.isPending} onClick={() => retrain.mutate()}>Retrain with moderator corrections</Button>
    </section>
  );
}

function SystemHealth() {
  const { data } = useQuery({ queryKey: ["system-health"], queryFn: () => api.get<Health>("/admin/system-health/").then((r) => r.data), refetchInterval: 30_000 });
  if (!data) return <Skeleton className="h-40" />;
  const ok = (b: boolean) => <Badge tone={b ? "primary" : "danger"}>{b ? "OK" : "Problem"}</Badge>;
  const l = data.last_24h;
  return (
    <section className="panel space-y-4 p-5">
      <h2 className="flex items-center gap-2 font-semibold"><Activity className="size-4 text-primary" />System health</h2>
      <div className="grid gap-3 sm:grid-cols-3 text-sm">
        <div className="flex items-center justify-between rounded-sg bg-surface-2 p-3"><span className="flex items-center gap-2"><Database className="size-4" />Database</span>{ok(data.database.ok)}</div>
        <div className="flex items-center justify-between rounded-sg bg-surface-2 p-3"><span>Cache / Redis</span>{ok(data.cache.ok)}</div>
        <div className="flex items-center justify-between rounded-sg bg-surface-2 p-3"><span className="flex items-center gap-2"><Timer className="size-4" />Scheduler</span>
          {data.scheduler.eager_mode ? <Badge>Dev (eager)</Badge> : ok(data.scheduler.ok)}</div>
      </div>
      <p className="text-sm text-muted">Last 24h: {l.runs ?? 0} runs, {l.failed ?? 0} failed, {l.rate_limited ?? 0} rate-limited · fetched {l.fetched ?? 0}, saved {l.created ?? 0}, published {l.published ?? 0}, held {l.held ?? 0}, duplicates {l.duplicates ?? 0}, irrelevant {l.irrelevant ?? 0}.</p>
      <p className="text-sm text-muted">Review queue: {data.review_queue.held} held · {data.review_queue.ai_detected_unreviewed} AI-detected awaiting review.</p>
      {data.quotas.length > 0 && <ul className="text-[13px]">{data.quotas.map((q) => <li key={q.connector}>{q.connector}: {q.used}{q.limit ? ` / ${q.limit}` : ""} {q.unit}</li>)}</ul>}
    </section>
  );
}

function Keywords() {
  const qc = useQueryClient();
  const { data: cats } = useCategories();
  const [cat, setCat] = useState("bkash-scam");
  const [term, setTerm] = useState("");
  const { data } = useQuery({ queryKey: ["keywords", cat], queryFn: () => api.get<Paginated<Keyword>>("/admin/keywords/", { params: { category: cat, page_size: 100 } }).then((r) => r.data) });
  const add = useMutation({ mutationFn: () => api.post("/admin/keywords/", { category: cat, term, language: /[ঀ-৿]/.test(term) ? "bn" : "en" }),
    onSuccess: () => { setTerm(""); qc.invalidateQueries({ queryKey: ["keywords"] }); }, onError: () => toast.error("Couldn't add (duplicate?)") });
  const del = useMutation({ mutationFn: (id: number) => api.delete(`/admin/keywords/${id}/`), onSuccess: () => qc.invalidateQueries({ queryKey: ["keywords"] }) });
  return (
    <section className="panel space-y-3 p-5">
      <h2 className="font-semibold">Category keywords</h2>
      <p className="text-[13px] text-muted">Keywords nudge the classifier between close categories. They never decide on their own whether something is a scam.</p>
      <div className="flex flex-wrap gap-2">
        <Select value={cat} onChange={(e) => setCat(e.target.value)} className="h-9 w-auto">{cats?.map((c) => <option key={c.slug} value={c.slug}>{c.name}</option>)}</Select>
        <Input value={term} onChange={(e) => setTerm(e.target.value)} placeholder="বাংলা or English term" className="h-9 w-56" />
        <Button size="sm" disabled={!term.trim()} onClick={() => add.mutate()}><Plus />Add</Button>
      </div>
      <div className="flex flex-wrap gap-1.5">{data?.results.map((k) => (
        <span key={k.id} className="inline-flex items-center gap-1 rounded-full border border-border px-2.5 py-1 text-[12.5px]">{k.term}
          <button onClick={() => del.mutate(k.id)} aria-label={`Remove ${k.term}`} className="text-muted hover:text-danger"><Trash2 className="size-3" /></button></span>))}</div>
    </section>
  );
}

export default function IntelSettings() {
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Intelligence" title="Classifier & publishing" description="Thresholds for automatic publishing, the local Bangla/English classifier, keywords and system health." />
      <SystemHealth />
      <div className="grid gap-6 lg:grid-cols-2"><Policy /><Classifier /></div>
      <Keywords />
    </div>
  );
}
