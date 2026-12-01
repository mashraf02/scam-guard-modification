import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, Eye, Save, Send } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input, Switch } from "@/components/ui/primitives";
import { api, errorMessage } from "@/lib/api";
import { cn, formatDate } from "@/lib/utils";
import type { HomeSection } from "@/types/api";

export default function HomepageBuilder() {
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["homepage-draft"], queryFn: () => api.get<{ sections: HomeSection[]; published_at: string | null }>("/site-config/homepage/").then((r) => r.data) });
  const [rows, setRows] = useState<HomeSection[]>([]);
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState("");
  useEffect(() => { if (data) setRows(data.sections); }, [data]);

  const update = (i: number, patch: Partial<HomeSection>) => { setRows((r) => r.map((x, j) => (j === i ? { ...x, ...patch } : x))); setDirty(true); };
  const move = (i: number, d: -1 | 1) => { setRows((r) => { const n = [...r]; [n[i], n[i + d]] = [n[i + d], n[i]]; return n; }); setDirty(true); };

  async function save() {
    setBusy("save");
    try { await api.put("/site-config/homepage/", { sections: rows }); setDirty(false); qc.invalidateQueries({ queryKey: ["homepage-draft"] }); toast.success("Draft saved"); return true; }
    catch (e) { toast.error(errorMessage(e)); return false; } finally { setBusy(""); }
  }
  async function publish() {
    if (dirty && !(await save())) return;
    setBusy("publish");
    try { await api.post("/site-config/homepage/publish/"); qc.invalidateQueries({ queryKey: ["site-config"] }); qc.invalidateQueries({ queryKey: ["homepage-draft"] }); toast.success("Homepage published"); }
    catch (e) { toast.error(errorMessage(e)); } finally { setBusy(""); }
  }
  async function preview() { if (dirty && !(await save())) return; window.open("/?preview=1", "_blank", "noopener"); }

  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Homepage builder" title="Sections, order and copy"
        description={`Changes are saved as a draft. Visitors see the published layout${data?.published_at ? `, last published ${formatDate(data.published_at)}` : ""}.`}
        actions={<>
          <Button variant="ghost" onClick={preview}><Eye /> Preview</Button>
          <Button variant="secondary" onClick={save} loading={busy === "save"} disabled={!dirty}><Save /> Save draft</Button>
          <Button onClick={publish} loading={busy === "publish"}><Send /> Publish</Button>
        </>} />
      <ol className="space-y-2">
        {rows.map((s, i) => (
          <li key={s.key} className={cn("panel grid gap-3 p-4 md:grid-cols-[auto_1fr_auto]", !s.is_enabled && "opacity-60")}>
            <div className="flex items-center gap-1 md:flex-col">
              <Button size="icon" variant="ghost" disabled={i === 0} onClick={() => move(i, -1)} aria-label={`Move ${s.key} up`}><ArrowUp /></Button>
              <span className="w-6 text-center font-mono text-[12px] text-muted">{i + 1}</span>
              <Button size="icon" variant="ghost" disabled={i === rows.length - 1} onClick={() => move(i, 1)} aria-label={`Move ${s.key} down`}><ArrowDown /></Button>
            </div>
            <div className="grid gap-2 sm:grid-cols-2">
              <label className="space-y-1 text-[12px] text-muted">Title<Input value={s.title} maxLength={80} onChange={(e) => update(i, { title: e.target.value })} /></label>
              <label className="space-y-1 text-[12px] text-muted">Description<Input value={s.description} maxLength={200} onChange={(e) => update(i, { description: e.target.value })} /></label>
              <p className="font-mono text-[11px] text-muted sm:col-span-2">section: {s.key}</p>
            </div>
            <div className="flex items-center gap-2 text-sm"><span className="text-muted">{s.is_enabled ? "Shown" : "Hidden"}</span><Switch checked={s.is_enabled} onChange={(v) => update(i, { is_enabled: v })} label={`Show ${s.title}`} /></div>
          </li>
        ))}
      </ol>
    </div>
  );
}
