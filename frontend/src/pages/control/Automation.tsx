import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, Play, Plus } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Badge, Input, Select, Switch } from "@/components/ui/primitives";
import { api, errorMessage } from "@/lib/api";
import { timeAgo } from "@/lib/utils";

type Job = { id: number; key: string; name: string; kind: string; enabled: boolean; interval_minutes: number; last_run_at: string | null; next_run_at: string | null; last_status: string; last_error: string; consecutive_failures: number; meta: { quota?: { date: string; units: number } } };
type Exec = { id: number; started_at: string; status: string; items: number; message: string; triggered_by: string };
type Source = { id: number; name: string; rss_url: string; method: string; trust_level: string; is_active: boolean; auto_publish: boolean; scan_minutes: number; last_run_at: string | null; last_error: string; permission_note: string };
type Channel = { id: number; channel_id: string; title: string; is_active: boolean; auto_publish: boolean; scan_minutes: number; last_run_at: string | null; last_error: string };

const TONE: Record<string, "primary" | "warning" | "danger" | "neutral"> = { success: "primary", retrying: "warning", not_configured: "warning", failed: "danger", never: "neutral" };

function JobRow({ j }: { j: Job }) {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [running, setRunning] = useState(false);
  const [interval, setIntervalValue] = useState(j.interval_minutes);
  useEffect(() => setIntervalValue(j.interval_minutes), [j.interval_minutes]);
  const { data: hist } = useQuery({ queryKey: ["job-exec", j.id], enabled: open, queryFn: () => api.get<Exec[]>(`/admin/jobs/${j.id}/executions/`).then((r) => r.data) });
  const patch = async (body: Partial<Job>) => { try { await api.patch(`/admin/jobs/${j.id}/`, body); qc.invalidateQueries({ queryKey: ["jobs"] }); } catch (e) { toast.error(errorMessage(e)); } };
  async function run() {
    setRunning(true);
    try { const { data } = await api.post<Exec>(`/admin/jobs/${j.id}/run/`); toast[data.status === "success" ? "success" : "error"](`${j.name}: ${data.message || data.status}`); qc.invalidateQueries({ queryKey: ["jobs"] }); qc.invalidateQueries({ queryKey: ["job-exec", j.id] }); }
    catch (e) { toast.error(errorMessage(e)); } finally { setRunning(false); }
  }
  return (
    <div className="border-b border-border last:border-0">
      <div className="grid items-center gap-3 p-3 text-sm md:grid-cols-[auto_1fr_120px_140px_auto]">
        <Switch checked={j.enabled} onChange={(v) => patch({ enabled: v })} label={`Enable ${j.name}`} />
        <button onClick={() => setOpen((o) => !o)} className="flex min-w-0 items-center gap-2 text-left">
          <ChevronDown className={`size-4 shrink-0 text-muted transition-transform ${open ? "rotate-180" : ""}`} />
          <span className="min-w-0"><span className="block truncate font-medium">{j.name}</span>
            <span className="block truncate text-[12px] text-muted">{j.last_error || `Last run ${j.last_run_at ? timeAgo(j.last_run_at) : "never"} · next ${j.next_run_at ? timeAgo(j.next_run_at) : "on enable"}`}</span></span>
        </button>
        <label className="flex items-center gap-1.5 text-[12px] text-muted">every<Input type="number" min={5} value={interval} className="h-8 w-16 px-2"
          onChange={(e) => setIntervalValue(Number(e.target.value))}
          onBlur={() => interval !== j.interval_minutes && patch({ interval_minutes: Math.max(5, interval) })} />min</label>
        <div className="flex items-center gap-2"><Badge tone={TONE[j.last_status] || "neutral"}>{j.last_status.replace("_", " ")}</Badge>
          {j.meta?.quota && <span className="font-mono text-[11px] text-muted" title="YouTube API units used today">{j.meta.quota.units}u</span>}</div>
        <Button size="sm" variant="secondary" onClick={run} loading={running}><Play /> Run now</Button>
      </div>
      {open && (
        <div className="space-y-1 bg-background/40 px-12 py-3 text-[12.5px]">
          {!hist?.length ? <p className="text-muted">No runs yet.</p> : hist.map((h) => (
            <div key={h.id} className="flex gap-3"><span className="w-28 shrink-0 text-muted">{timeAgo(h.started_at)}</span><Badge tone={TONE[h.status] || (h.status === "error" ? "danger" : "neutral")}>{h.status}</Badge>
              <span className="min-w-0 flex-1 truncate text-muted" title={h.message}>{h.message}</span><span className="text-muted">{h.triggered_by}</span></div>
          ))}
        </div>
      )}
    </div>
  );
}

function Sources() {
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["news-sources"], queryFn: () => api.get<Source[]>("/admin/news-sources/").then((r) => r.data) });
  const [f, setF] = useState({ name: "", rss_url: "", trust_level: "medium", permission_note: "" });
  const refresh = () => { qc.invalidateQueries({ queryKey: ["news-sources"] }); qc.invalidateQueries({ queryKey: ["jobs"] }); };
  const patch = (id: number, body: Partial<Source>) => api.patch(`/admin/news-sources/${id}/`, body).then(refresh).catch((e) => toast.error(errorMessage(e)));
  async function add(e: React.FormEvent) {
    e.preventDefault();
    try { await api.post("/admin/news-sources/", { ...f, method: "rss", is_active: true }); setF({ name: "", rss_url: "", trust_level: "medium", permission_note: "" }); refresh(); toast.success("Source added"); }
    catch (x) { toast.error(errorMessage(x)); }
  }
  return (
    <section className="space-y-3">
      <h2 className="font-semibold">News sources</h2>
      <div className="panel divide-y divide-border">
        {data?.map((s) => (
          <div key={s.id} className="flex flex-wrap items-center gap-3 p-3 text-sm">
            <Switch checked={s.is_active} onChange={(v) => patch(s.id, { is_active: v })} label={`Activate ${s.name}`} />
            <div className="min-w-0 flex-1 basis-48"><p className="font-medium">{s.name}</p><p className="truncate text-[12px] text-muted">{s.rss_url || s.permission_note || "No feed URL"}</p></div>
            <Badge>{s.trust_level} trust</Badge>
            <label className="flex items-center gap-2 text-[12px] text-muted">Auto-publish<Switch checked={s.auto_publish} onChange={(v) => patch(s.id, { auto_publish: v })} label="Auto-publish" /></label>
          </div>
        ))}
      </div>
      <form onSubmit={add} className="panel grid gap-2 p-3 md:grid-cols-[1fr_2fr_120px_auto]">
        <Input placeholder="Source name" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} required />
        <Input placeholder="RSS feed URL (confirm reuse is permitted)" type="url" value={f.rss_url} onChange={(e) => setF({ ...f, rss_url: e.target.value })} required />
        <Select value={f.trust_level} onChange={(e) => setF({ ...f, trust_level: e.target.value })}><option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option></Select>
        <Button type="submit"><Plus /> Add</Button>
      </form>
      <p className="text-[12px] text-muted">Auto-publish only applies to high-trust sources; everything else goes to the review queue.</p>
    </section>
  );
}

function Channels() {
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["yt-channels"], queryFn: () => api.get<Channel[]>("/admin/youtube-channels/").then((r) => r.data) });
  const [cid, setCid] = useState("");
  const refresh = () => { qc.invalidateQueries({ queryKey: ["yt-channels"] }); qc.invalidateQueries({ queryKey: ["jobs"] }); };
  async function add(e: React.FormEvent) {
    e.preventDefault();
    try { await api.post("/admin/youtube-channels/", { channel_id: cid.trim() }); setCid(""); refresh(); toast.success("Channel added"); } catch (x) { toast.error(errorMessage(x)); }
  }
  return (
    <section className="space-y-3">
      <h2 className="font-semibold">YouTube channels</h2>
      <div className="panel divide-y divide-border">
        {!data?.length && <p className="p-3 text-sm text-muted">No channels yet. Add the channel ID (starts with UC) of investigative or awareness channels you've approved.</p>}
        {data?.map((c) => (
          <div key={c.id} className="flex flex-wrap items-center gap-3 p-3 text-sm">
            <Switch checked={c.is_active} onChange={(v) => api.patch(`/admin/youtube-channels/${c.id}/`, { is_active: v }).then(refresh)} label={`Activate ${c.title || c.channel_id}`} />
            <div className="min-w-0 flex-1 basis-48"><p className="font-medium">{c.title || c.channel_id}</p><p className="truncate font-mono text-[12px] text-muted">{c.channel_id}{c.last_error && ` · ${c.last_error}`}</p></div>
          </div>
        ))}
      </div>
      <form onSubmit={add} className="panel flex gap-2 p-3"><Input placeholder="UCxxxxxxxxxxxxxxxxxxxxxx" value={cid} onChange={(e) => setCid(e.target.value)} className="font-mono" pattern="UC[\w-]{22}" title="A channel ID starts with UC and has 24 characters" required /><Button type="submit"><Plus /> Add channel</Button></form>
    </section>
  );
}

export default function Automation() {
  const { data: jobs } = useQuery({ queryKey: ["jobs"], queryFn: () => api.get<Job[]>("/admin/jobs/").then((r) => r.data), refetchInterval: 30_000 });
  return (
    <div className="space-y-8">
      <PageHeader eyebrow="Automation center" title="Sources and scheduled jobs" description="Jobs run on Celery beat. Failed runs retry with backoff, up to three attempts. Missing credentials show as not configured." />
      <section className="space-y-3"><h2 className="font-semibold">Jobs</h2><div className="panel">{jobs?.map((j) => <JobRow key={j.id} j={j} />)}</div></section>
      <div className="grid gap-8 xl:grid-cols-2 [&>*]:min-w-0"><Sources /><Channels /></div>
    </div>
  );
}
