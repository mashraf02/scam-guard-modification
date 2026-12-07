import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { KeyRound, Play, RefreshCw, Search, Settings2, SquarePlay } from "lucide-react";
import { useMemo, useState } from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/overlay";
import { Badge, Field, Input, Segmented, Select, Skeleton, Switch, Textarea } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { compact, timeAgo } from "@/lib/utils";

export type Connector = {
  id: number; platform: number; platform_name: string; platform_kind: string; name: string; connector_type: string; label: string;
  config: Record<string, unknown>; enabled: boolean; trust_tier: string; interval_minutes: number; status: string; status_detail: string;
  last_run_at: string | null; last_success_at: string | null; next_run_at: string | null; last_error: string; consecutive_failures: number;
  total_collected: number; total_published: number; total_failed_requests: number; failed_24h: number;
  quota: { used?: number; limit?: number; unit?: string; date?: string }; credentials: { name: string; source: string | null }[];
};
type Creds = { can_store: boolean; items: { name: string; used_by: string[]; source: "env" | "admin" | null }[] };

const STATUS_TONE: Record<string, "primary" | "neutral" | "danger" | "warning"> = {
  active: "primary", pending_configuration: "neutral", error: "danger", disabled: "neutral", unavailable: "warning",
};
const STATUS_LABEL: Record<string, string> = {
  active: "Active", pending_configuration: "Pending configuration", error: "Error", disabled: "Disabled", unavailable: "No supported API",
};

function Health({ c }: { c: Connector }) {
  return <Badge tone={STATUS_TONE[c.status]} title={c.status_detail || c.last_error || undefined}>{STATUS_LABEL[c.status] ?? c.status}</Badge>;
}

function EditConnector({ c, onClose }: { c: Connector; onClose: () => void }) {
  const qc = useQueryClient();
  const [interval, setInterval] = useState(c.interval_minutes);
  const [trust, setTrust] = useState(c.trust_tier);
  const [enabled, setEnabled] = useState(c.enabled);
  const [config, setConfig] = useState(JSON.stringify(c.config, null, 2));
  const [handle, setHandle] = useState("");
  const save = useMutation({
    mutationFn: () => api.patch(`/admin/connectors/${c.id}/`, { interval_minutes: interval, trust_tier: trust, enabled, config: JSON.parse(config) }),
    onSuccess: () => { toast.success("Saved. The next run will use these settings."); qc.invalidateQueries({ queryKey: ["connectors"] }); onClose(); },
    onError: (e: unknown) => toast.error((e as { response?: { data?: Record<string, string[]> } }).response?.data ? JSON.stringify((e as { response: { data: unknown } }).response.data) : "Couldn't save. Is the config valid JSON?"),
  });
  const resolve = useMutation({
    mutationFn: () => api.post<{ channel_id: string }>("/admin/resolve-youtube/", { value: handle }).then((r) => r.data),
    onSuccess: (d) => {
      const cfg = JSON.parse(config);
      cfg.channel_ids = Array.from(new Set([...(cfg.channel_ids || []), d.channel_id]));
      delete cfg.setup;
      setConfig(JSON.stringify(cfg, null, 2)); setEnabled(true); setHandle("");
      toast.success(`Added ${d.channel_id}`);
    },
    onError: (e: unknown) => toast.error((e as { response?: { data?: { detail?: string } } }).response?.data?.detail ?? "Couldn't resolve"),
  });
  return (
    <div className="space-y-4">
      <p className="text-sm text-muted">{c.label} · {c.platform_name}</p>
      {c.status_detail && <p className="rounded-sg bg-surface-2 p-3 text-[13px]">{c.status_detail}</p>}
      <div className="flex items-center justify-between"><span className="text-sm font-medium">Enabled</span><Switch checked={enabled} onChange={setEnabled} label="Enabled" /></div>
      <Field label="Check every (minutes)" hint="Minimum 5. Respect each source's rate limits."><Input type="number" min={5} value={interval} onChange={(e) => setInterval(+e.target.value)} /></Field>
      <Field label="Trust tier" hint="Official and established sources are published automatically (rule A). Others need high confidence and get an 'AI detected' label (rule B).">
        <Select value={trust} onChange={(e) => setTrust(e.target.value)}>
          <option value="official">Official / government</option><option value="established">Established news source</option>
          <option value="community">Community / social</option><option value="unverified">Unverified</option>
        </Select>
      </Field>
      {c.connector_type === "youtube_rss" && (
        <Field label="Add a YouTube channel" hint="Paste @handle, channel URL or UC… ID">
          <div className="flex gap-2"><Input value={handle} onChange={(e) => setHandle(e.target.value)} placeholder="@somoynews360" />
            <Button type="button" variant="secondary" loading={resolve.isPending} onClick={() => resolve.mutate()} disabled={!handle.trim()}><SquarePlay />Add</Button></div>
        </Field>
      )}
      <Field label="Config (JSON, no secrets)" hint="API keys go in Credentials, never here."><Textarea rows={8} value={config} onChange={(e) => setConfig(e.target.value)} className="font-mono text-[12.5px]" /></Field>
      <div className="flex justify-end gap-2"><Button variant="ghost" onClick={onClose}>Cancel</Button><Button loading={save.isPending} onClick={() => save.mutate()}>Save</Button></div>
    </div>
  );
}

function Credentials() {
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["credentials"], queryFn: () => api.get<Creds>("/admin/credentials/").then((r) => r.data) });
  const [vals, setVals] = useState<Record<string, string>>({});
  const set = useMutation({
    mutationFn: (name: string) => api.post("/admin/credentials/", { name, value: vals[name] }),
    onSuccess: (_, name) => { toast.success(`${name} saved (encrypted)`); setVals((v) => ({ ...v, [name]: "" })); qc.invalidateQueries({ queryKey: ["credentials"] }); qc.invalidateQueries({ queryKey: ["connectors"] }); },
    onError: (e: unknown) => toast.error((e as { response?: { data?: { detail?: string } } }).response?.data?.detail ?? "Couldn't save"),
  });
  const del = useMutation({
    mutationFn: (name: string) => api.delete("/admin/credentials/", { params: { name } }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["credentials"] }),
  });
  if (!data) return <Skeleton className="h-40" />;
  return (
    <div className="space-y-3">
      {!data.can_store && <p className="rounded-sg bg-warning/10 p-3 text-[13px] text-warning">Set CREDENTIALS_ENCRYPTION_KEY on the server to store keys here. Until then, put keys in the .env file.</p>}
      <ul className="divide-y divide-border">
        {data.items.map((c) => (
          <li key={c.name} className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center">
            <div className="min-w-0 flex-1"><p className="font-mono text-[13px]">{c.name}</p><p className="truncate text-[12px] text-muted">{c.used_by.join(", ")}</p></div>
            {c.source ? <Badge tone="primary">{c.source === "env" ? "Set in environment" : "Set in admin"}</Badge> : <Badge>Not set</Badge>}
            {c.source !== "env" && (
              <div className="flex gap-1.5">
                <Input type="password" autoComplete="off" placeholder="Paste value" value={vals[c.name] ?? ""} onChange={(e) => setVals((v) => ({ ...v, [c.name]: e.target.value }))} className="h-8 w-48" />
                <Button size="sm" disabled={!vals[c.name] || !data.can_store} onClick={() => set.mutate(c.name)}>Save</Button>
                {c.source === "admin" && <Button size="sm" variant="ghost" onClick={() => del.mutate(c.name)}>Remove</Button>}
              </div>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function Sources() {
  const qc = useQueryClient();
  const [kind, setKind] = useState("");
  const [q, setQ] = useState("");
  const [edit, setEdit] = useState<Connector | null>(null);
  const [creds, setCreds] = useState(false);
  const { data, isLoading, refetch, isFetching } = useQuery({ queryKey: ["connectors"], queryFn: () => api.get<Connector[]>("/admin/connectors/").then((r) => r.data), refetchInterval: 30_000 });
  const run = useMutation({
    mutationFn: (id: number) => api.post(`/admin/connectors/${id}/run/`),
    onSuccess: () => { toast.success("Run started"); setTimeout(() => qc.invalidateQueries({ queryKey: ["connectors"] }), 1500); },
  });
  const toggle = useMutation({
    mutationFn: (c: Connector) => api.patch(`/admin/connectors/${c.id}/`, { enabled: !c.enabled }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["connectors"] }),
  });
  const rows = useMemo(() => (data ?? []).filter((c) => (!kind || c.platform_kind === kind || (kind === "attention" && ["error", "pending_configuration"].includes(c.status)))
    && (!q || `${c.name} ${c.platform_name}`.toLowerCase().includes(q.toLowerCase()))), [data, kind, q]);
  const by = (s: string) => (data ?? []).filter((c) => c.status === s).length;

  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Collection" title="Sources & connectors" description="Health of every source. Connectors run on their own schedule; one failing never stops the others."
        actions={<><Button variant="secondary" onClick={() => setCreds(true)}><KeyRound />API credentials</Button><Button variant="ghost" onClick={() => refetch()} loading={isFetching}><RefreshCw />Refresh</Button></>} />
      <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
        {[["active", "Active"], ["pending_configuration", "Pending configuration"], ["error", "Errors"], ["unavailable", "No supported API"], ["disabled", "Disabled"]].map(([k, l]) => (
          <div key={k} className="panel p-4"><p className="font-display text-2xl font-semibold">{by(k)}</p><p className="text-[12.5px] text-muted">{l}</p></div>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <Segmented label="Kind" value={kind} onChange={setKind} options={[{ value: "", label: "All" }, { value: "attention", label: "Needs attention" }, { value: "news", label: "News" }, { value: "tv", label: "TV" },
          { value: "video", label: "Video" }, { value: "social", label: "Social" }, { value: "threat_intel", label: "Threat intel" }, { value: "search", label: "Search" }]} />
        <div className="relative ml-auto"><Search className="absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted" /><Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Filter" className="h-9 w-56 pl-8" /></div>
      </div>
      {isLoading ? <Skeleton className="h-96" /> : (
        <div className="panel max-h-[70vh] overflow-auto">
          <table className="w-full min-w-[1000px] text-sm">
            <thead className="sticky top-0 z-10 border-b border-border bg-surface text-left text-[12px] text-muted">
              <tr>{["Connector", "Status", "Last success", "Collected", "Published", "Failed (24h / total)", "Quota today", "Next run", ""].map((h) => <th key={h} className="px-3 py-2.5 font-medium">{h}</th>)}</tr>
            </thead>
            <tbody className="divide-y divide-border">
              {rows.map((c) => (
                <tr key={c.id} className={c.enabled ? "" : "opacity-60"}>
                  <td className="px-3 py-2.5"><p className="font-medium">{c.name}</p><p className="text-[12px] text-muted">{c.label} · every {c.interval_minutes}m · {c.trust_tier}</p></td>
                  <td className="px-3 py-2.5"><Health c={c} />{c.consecutive_failures > 0 && <p className="mt-1 text-[11.5px] text-danger">{c.consecutive_failures} failures in a row</p>}</td>
                  <td className="px-3 py-2.5 text-muted">{c.last_success_at ? timeAgo(c.last_success_at) : "never"}</td>
                  <td className="px-3 py-2.5 font-mono">{compact(c.total_collected)}</td>
                  <td className="px-3 py-2.5 font-mono">{compact(c.total_published)}</td>
                  <td className="px-3 py-2.5 font-mono">{c.failed_24h} / {c.total_failed_requests}</td>
                  <td className="px-3 py-2.5 font-mono text-[12px]">{c.quota?.used != null ? `${c.quota.used}${c.quota.limit ? ` / ${c.quota.limit}` : ""} ${c.quota.unit ?? ""}` : "—"}</td>
                  <td className="px-3 py-2.5 text-muted">{c.enabled && c.next_run_at ? (new Date(c.next_run_at) <= new Date() ? "Due now" : timeAgo(c.next_run_at)) : "—"}</td>
                  <td className="px-3 py-2.5">
                    <div className="flex justify-end gap-1">
                      <Switch checked={c.enabled} onChange={() => toggle.mutate(c)} label={`Enable ${c.name}`} />
                      <Button size="icon" variant="ghost" title="Run now" disabled={!c.enabled || c.status === "unavailable"} onClick={() => run.mutate(c.id)}><Play /></Button>
                      <Button size="icon" variant="ghost" title="Settings" onClick={() => setEdit(c)}><Settings2 /></Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <FacebookPanel />
      <Dialog open={!!edit} onOpenChange={(o) => !o && setEdit(null)}>
        <DialogContent title={edit?.name ?? ""}>{edit && <EditConnector c={edit} onClose={() => setEdit(null)} />}</DialogContent>
      </Dialog>
      <Dialog open={creds} onOpenChange={setCreds}>
        <DialogContent title="API credentials" className="max-w-2xl"><p className="mb-3 text-[13px] text-muted">Values are encrypted and never shown again. Environment variables always take priority.</p><Credentials /></DialogContent>
      </Dialog>
    </div>
  );
}

type EmbedRow = { id: number; platform: string; name: string; url: string; description: string; order: number; is_active: boolean };
type FbStatus = { configured: boolean; max_per_day: number; recent: { post: string; title: string; fb_post_id: string; error: string; shared_at: string }[] };

/** Official pages shown with the Facebook Page Plugin + status of sharing alerts to your own Facebook Page. */
export function FacebookPanel() {
  const qc = useQueryClient();
  const { data: rows } = useQuery({ queryKey: ["admin-embeds"], queryFn: () => api.get<EmbedRow[]>("/admin/social-embeds/").then((r) => r.data) });
  const { data: fb } = useQuery({ queryKey: ["admin-facebook"], queryFn: () => api.get<FbStatus>("/admin/facebook/").then((r) => r.data) });
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const add = useMutation({
    mutationFn: () => api.post("/admin/social-embeds/", { platform: "facebook", name, url, description: "", order: (rows?.length ?? 0) + 1, is_active: true }),
    onSuccess: () => { setName(""); setUrl(""); qc.invalidateQueries({ queryKey: ["admin-embeds"] }); toast.success("Page added"); },
    onError: (e: unknown) => toast.error(JSON.stringify((e as { response?: { data?: unknown } }).response?.data ?? "Failed")),
  });
  const del = useMutation({ mutationFn: (id: number) => api.delete(`/admin/social-embeds/${id}/`), onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-embeds"] }) });
  return (
    <section className="panel space-y-4 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold">Facebook</h2>
        <Badge tone={fb?.configured ? "primary" : "neutral"}>{fb?.configured ? `Sharing to your Page (max ${fb.max_per_day}/day)` : "Page sharing off: set META_PAGE_ID + META_PAGE_ACCESS_TOKEN"}</Badge>
      </div>
      <p className="text-[13px] text-muted">Official public pages shown on /sources with Facebook's Page Plugin. Nothing is collected from them.</p>
      <ul className="divide-y divide-border">
        {rows?.map((r) => (
          <li key={r.id} className="flex items-center gap-3 py-2 text-sm">
            <span className="min-w-0 flex-1 truncate"><b>{r.name}</b> <span className="text-muted">{r.url}</span></span>
            <Button size="sm" variant="ghost" onClick={() => del.mutate(r.id)}>Remove</Button>
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap gap-2">
        <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Page name" className="h-9 w-48" />
        <Input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://www.facebook.com/…" className="h-9 min-w-0 flex-1" />
        <Button size="sm" disabled={!name.trim() || !url.trim()} loading={add.isPending} onClick={() => add.mutate()}>Add page</Button>
      </div>
      {fb?.recent.length ? (
        <div><p className="mb-1 text-[12.5px] font-medium">Recently shared</p>
          <ul className="space-y-1 text-[12.5px]">{fb.recent.slice(0, 5).map((s) => <li key={s.post} className={s.error ? "text-danger" : "text-muted"}>{s.title}{s.error ? ` · ${s.error}` : ""}</li>)}</ul></div>
      ) : null}
    </section>
  );
}
