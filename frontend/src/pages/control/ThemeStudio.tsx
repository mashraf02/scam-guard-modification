import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Copy, RotateCcw, Save, Send, TriangleAlert } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Badge, Input, Segmented, Select } from "@/components/ui/primitives";
import { api, errorMessage } from "@/lib/api";
import { contrast, onColor, themeVars } from "@/lib/theme";
import { cn, formatDate } from "@/lib/utils";
import type { ThemeTokens } from "@/types/api";

type Theme = { id: number; version: number; name: string; status: "draft" | "published" | "archived"; tokens: Partial<ThemeTokens>; note: string; created_by: string | null; created_at: string; published_at: string | null };

const COLORS: [keyof ThemeTokens, string][] = [
  ["background", "Background"], ["surface", "Surface"], ["surface_2", "Secondary surface"], ["border", "Borders"],
  ["primary", "Primary accent"], ["secondary", "Secondary accent"], ["text", "Primary text"], ["text_muted", "Secondary text"],
  ["danger", "Danger"], ["warning", "Warning"],
];
const CHECKS: [keyof ThemeTokens, keyof ThemeTokens, number][] = [
  ["text", "background", 4.5], ["text", "surface", 4.5], ["text", "surface_2", 4.5], ["text_muted", "surface", 3], ["text_muted", "background", 3],
];

function Preview({ t }: { t: ThemeTokens }) {
  return (
    <div style={themeVars(t) as React.CSSProperties} data-mode={t.mode} className="overflow-hidden rounded-sg-lg border border-border bg-background font-sans text-foreground">
      <div className="flex items-center justify-between border-b border-border px-4 py-3">
        <span className="font-display font-semibold">ScamGuard</span>
        <span className="rounded-sg bg-primary px-3 py-1.5 text-[12px] font-medium text-on-primary">Report a scam</span>
      </div>
      <div className="space-y-3 p-4">
        <p className="eyebrow">Live preview</p>
        <h3 className="font-display text-2xl font-semibold leading-tight">See the scam. <span className="text-primary">Protect the next person.</span></h3>
        <p className="text-sm text-muted">Secondary text on the page background.</p>
        <div className="panel space-y-2 p-3">
          <div className="flex items-center justify-between"><span className="text-sm font-medium">Fake bKash support call</span>
            <span className="inline-flex items-center gap-1 rounded-full border border-secondary/30 bg-secondary/10 px-2 text-[11px] text-secondary">Community reported</span></div>
          <p className="text-[13px] text-muted">The caller asked for an OTP to “keep the account active”.</p>
          <div className="flex gap-2 text-[11px]"><span className="rounded-full border border-danger/30 bg-danger/10 px-2 text-danger">High risk</span><span className="rounded-full border border-warning/30 bg-warning/10 px-2 text-warning">Under review</span></div>
        </div>
        <div className="panel-2 grid grid-cols-3 divide-x divide-border text-center">
          {[["Submissions", "128"], ["Verified", "41"], ["Pending", "12"]].map(([l, v]) => <div key={l} className="p-2"><p className="text-[11px] text-muted">{l}</p><p className="font-mono">{v}</p></div>)}
        </div>
        <div className="flex gap-2"><span className="rounded-sg bg-primary px-3 py-2 text-[13px] font-medium text-on-primary">Primary</span><span className="rounded-sg border border-border bg-surface-2 px-3 py-2 text-[13px]">Secondary</span><span className="rounded-sg bg-danger px-3 py-2 text-[13px] text-on-danger">Danger</span></div>
      </div>
    </div>
  );
}

export default function ThemeStudio() {
  const qc = useQueryClient();
  const { data: themes } = useQuery({ queryKey: ["themes"], queryFn: () => api.get<Theme[]>("/site-config/themes/").then((r) => r.data) });
  const { data: presets } = useQuery({ queryKey: ["theme-presets"], queryFn: () => api.get<Record<string, ThemeTokens>>("/site-config/themes/presets/").then((r) => r.data) });
  const live = themes?.find((t) => t.status === "published");
  const [editing, setEditing] = useState<Theme | null>(null);
  const [tokens, setTokens] = useState<ThemeTokens | null>(null);
  const [name, setName] = useState("");
  const [busy, setBusy] = useState("");

  useEffect(() => {
    if (!tokens && presets && themes) {
      const base = { ...presets.wave, ...(live?.tokens || {}) } as ThemeTokens;
      setTokens(base); setName(`${live?.name || "Theme"} v${(themes[0]?.version || 0) + 1}`);
    }
  }, [presets, themes, live, tokens]);

  const checks = useMemo(() => tokens ? [
    ...CHECKS.map(([fg, bg, min]) => ({ label: `${fg.replace("_", " ")} on ${bg.replace("_", " ")}`, r: contrast(tokens[fg] as string, tokens[bg] as string), min })),
    { label: "button text on primary", r: contrast(tokens.primary, onColor(tokens.primary)), min: 4.5 },
  ] : [], [tokens]);
  const failing = checks.filter((c) => c.r < c.min);
  const refresh = () => { qc.invalidateQueries({ queryKey: ["themes"] }); qc.invalidateQueries({ queryKey: ["site-config"] }); };

  async function saveDraft(): Promise<Theme | null> {
    setBusy("save");
    try {
      const body = { name, tokens };
      const t = editing?.status === "draft" ? (await api.patch(`/site-config/themes/${editing.id}/`, body)).data : (await api.post("/site-config/themes/", body)).data;
      setEditing(t); refresh(); toast.success(`Draft v${t.version} saved`); return t;
    } catch (e) { toast.error(errorMessage(e)); return null; } finally { setBusy(""); }
  }
  async function publish(t?: Theme | null) {
    const target = t ?? (await saveDraft());
    if (!target) return;
    setBusy("publish");
    try { await api.post(`/site-config/themes/${target.id}/publish/`); refresh(); toast.success(`v${target.version} is now live`); setEditing(null); }
    catch (e) { toast.error(errorMessage(e)); } finally { setBusy(""); }
  }
  function load(t: Theme) {
    setTokens({ ...presets!.wave, ...t.tokens } as ThemeTokens); setName(t.status === "draft" ? t.name : `${t.name} (edited)`); setEditing(t.status === "draft" ? t : null);
  }

  if (!tokens) return <PageHeader eyebrow="Theme Studio" title="Loading…" />;
  const set = <K extends keyof ThemeTokens>(k: K, v: ThemeTokens[K]) => setTokens({ ...tokens, [k]: v });

  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Theme Studio" title="Colors, type and shape"
        description="Edit supported tokens, check readability, then publish. Every published version is kept so you can roll back."
        actions={<>
          <Button variant="secondary" onClick={saveDraft} loading={busy === "save"}><Save /> Save draft</Button>
          <Button onClick={() => publish(editing)} loading={busy === "publish"} disabled={failing.length > 0}><Send /> Publish</Button>
        </>} />
      <div className="grid gap-6 xl:grid-cols-[1fr_1fr_260px]">
        <section className="panel space-y-5 p-5">
          <div className="flex flex-wrap items-center gap-2">
            <Input value={name} onChange={(e) => setName(e.target.value)} className="h-9 flex-1" aria-label="Theme name" />
            {presets && Object.keys(presets).map((k) => <Button key={k} size="sm" variant="ghost" onClick={() => setTokens({ ...presets[k] })}>{k} preset</Button>)}
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            {COLORS.map(([k, label]) => (
              <label key={k} className="flex items-center gap-3 rounded-sg border border-border p-2">
                <input type="color" value={tokens[k] as string} onChange={(e) => set(k, e.target.value.toUpperCase() as never)} className="size-8 cursor-pointer rounded border-0 bg-transparent" aria-label={label} />
                <span className="min-w-0 flex-1"><span className="block text-[13px]">{label}</span>
                  <input value={tokens[k] as string} onChange={(e) => /^#[0-9a-fA-F]{0,6}$/.test(e.target.value) && set(k, e.target.value.toUpperCase() as never)} className="w-full bg-transparent font-mono text-[12px] text-muted outline-none" aria-label={`${label} hex`} /></span>
              </label>
            ))}
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="space-y-1 text-[13px]">Typeface<Select value={tokens.font} onChange={(e) => set("font", e.target.value as ThemeTokens["font"])}>
              <option value="geist">Geist</option><option value="manrope">Manrope</option><option value="inter">Inter</option><option value="editorial">Editorial (serif headings)</option></Select></label>
            <label className="space-y-1 text-[13px]">Mode<Select value={tokens.mode} onChange={(e) => set("mode", e.target.value as ThemeTokens["mode"])}><option value="dark">Dark</option><option value="light">Light</option></Select></label>
          </div>
          <div className="flex flex-wrap gap-4">
            <div className="space-y-1 text-[13px]">Corner radius<Segmented label="Radius" value={tokens.radius} onChange={(v) => set("radius", v)} options={[{ value: "sm", label: "Small" }, { value: "md", label: "Medium" }, { value: "lg", label: "Large" }]} /></div>
            <div className="space-y-1 text-[13px]">Density<Segmented label="Density" value={tokens.density} onChange={(v) => set("density", v)} options={[{ value: "compact", label: "Compact" }, { value: "comfortable", label: "Comfortable" }]} /></div>
          </div>
          <div className="space-y-1.5">
            <p className="text-[13px] font-medium">Readability checks</p>
            {checks.map((c) => (
              <div key={c.label} className="flex items-center gap-2 text-[12.5px]">
                {c.r >= c.min ? <CheckCircle2 className="size-3.5 text-primary" /> : <TriangleAlert className="size-3.5 text-danger" />}
                <span className="flex-1 text-muted first-letter:uppercase">{c.label}</span><span className={cn("font-mono", c.r < c.min && "text-danger")}>{c.r}:1</span><span className="w-12 text-right text-muted">≥{c.min}</span>
              </div>
            ))}
            {failing.length > 0 && <p className="pt-1 text-[12.5px] text-danger">Fix the failing pairs before publishing. The server checks this too.</p>}
          </div>
        </section>
        <section className="space-y-2"><p className="eyebrow">Preview</p><Preview t={tokens} /></section>
        <aside className="space-y-2">
          <p className="eyebrow">Versions</p>
          {themes?.map((t) => (
            <div key={t.id} className={cn("panel space-y-1.5 p-3", editing?.id === t.id && "border-primary/60")}>
              <div className="flex items-center gap-2"><span className="font-mono text-[12px]">v{t.version}</span>
                <Badge tone={t.status === "published" ? "primary" : t.status === "draft" ? "warning" : "neutral"}>{t.status}</Badge></div>
              <p className="truncate text-sm">{t.name}</p>
              <p className="text-[11.5px] text-muted">{t.published_at ? `Published ${formatDate(t.published_at)}` : `Created ${formatDate(t.created_at)}`}{t.created_by ? ` · ${t.created_by}` : ""}</p>
              <div className="flex gap-1">
                <Button size="sm" variant="ghost" onClick={() => load(t)}><Copy /> {t.status === "draft" ? "Edit" : "Load"}</Button>
                {t.status === "archived" && <Button size="sm" variant="ghost" onClick={() => publish(t)}><RotateCcw /> Roll back</Button>}
              </div>
            </div>
          ))}
        </aside>
      </div>
    </div>
  );
}
