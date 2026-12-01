import { ArrowLeft, Check, ExternalLink, ShieldOff } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ErrorState } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/primitives";
import { cn } from "@/lib/utils";
import { useRecoveryGuide } from "@/services/queries";

const PHASES = [["immediate", "Right now"], ["recover", "Recover"], ["after", "After you're back in"]];

export default function RecoveryDetail() {
  const { slug } = useParams();
  const [situation, setSituation] = useState<string>();
  const { data: g, isLoading, isError } = useRecoveryGuide(slug, situation);
  const key = `sg-recovery-${slug}-${situation || "all"}`;
  const [done, setDone] = useState<Record<string, boolean>>({});
  useEffect(() => { try { setDone(JSON.parse(localStorage.getItem(key) || "{}")); } catch { setDone({}); } }, [key]);
  const toggle = (id: number) => setDone((d) => { const n = { ...d, [id]: !d[id] }; try { localStorage.setItem(key, JSON.stringify(n)); } catch { /* ignore */ } return n; });

  if (isLoading && !g) return <div className="mx-auto max-w-3xl space-y-3 px-4 py-12"><Skeleton className="h-10" /><Skeleton className="h-80" /></div>;
  if (isError || !g) return <div className="mx-auto max-w-3xl px-4 py-12"><ErrorState message="This guide isn't available." /></div>;
  const steps = g.steps || [];
  const count = steps.filter((s) => done[s.id]).length;

  return (
    <div className="mx-auto max-w-3xl space-y-8 px-4 py-10 sm:px-6">
      <Link to="/recovery" className="inline-flex items-center gap-1.5 text-[13px] text-muted hover:text-foreground"><ArrowLeft className="size-4" /> Recovery center</Link>
      <header className="space-y-3">
        <h1 className="text-3xl font-semibold">{g.title}</h1>
        <p className="text-muted">{g.summary}</p>
        <Button asChild><a href={g.official_url} target="_blank" rel="noopener noreferrer">{g.official_label} <ExternalLink /></a></Button>
        <p className="text-[12.5px] text-muted">Opens the provider's own website: {new URL(g.official_url).hostname}</p>
      </header>

      {g.situations.length > 0 && (
        <section className="space-y-2">
          <h2 className="text-sm font-medium">What's happening?</h2>
          <div className="grid gap-2 sm:grid-cols-2" role="radiogroup">
            {g.situations.map((s) => (
              <button key={s.key} role="radio" aria-checked={situation === s.key} onClick={() => setSituation(situation === s.key ? undefined : s.key)}
                className={cn("rounded-sg border p-3 text-left text-sm transition-colors", situation === s.key ? "border-primary/60 bg-primary/10" : "border-border hover:border-primary/40")}>{s.label}</button>
            ))}
          </div>
        </section>
      )}

      <section className="space-y-6">
        <div className="flex items-center justify-between"><h2 className="font-semibold">Your checklist</h2><span className="font-mono text-[12px] text-muted">{count}/{steps.length} done</span></div>
        <div className="h-1.5 overflow-hidden rounded-full bg-surface-2"><div className="h-full bg-primary transition-all" style={{ width: `${steps.length ? (count / steps.length) * 100 : 0}%` }} /></div>
        {PHASES.map(([phase, label]) => {
          const list = steps.filter((s) => s.phase === phase);
          if (!list.length) return null;
          return (
            <div key={phase}>
              <p className="eyebrow mb-2">{label}</p>
              <ul className="space-y-2">
                {list.map((s) => (
                  <li key={s.id} className={cn("panel flex items-start gap-3 p-4", done[s.id] && "opacity-60")}>
                    <button onClick={() => toggle(s.id)} aria-pressed={!!done[s.id]} aria-label={`Mark "${s.text}" as done`}
                      className={cn("mt-0.5 grid size-5 shrink-0 place-items-center rounded border", done[s.id] ? "border-primary bg-primary text-on-primary" : "border-border")}>
                      {done[s.id] && <Check className="size-3.5" />}
                    </button>
                    <div className="min-w-0 flex-1 space-y-1">
                      <p className={cn("text-sm", done[s.id] && "line-through")}>{s.text}</p>
                      {s.detail && <p className="text-[13px] text-muted">{s.detail}</p>}
                      {s.link && <a href={s.link} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-[13px] text-primary">{s.link_label || "Open"} <ExternalLink className="size-3" /></a>}
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          );
        })}
      </section>
      <div className="flex gap-3 rounded-sg border border-border p-4 text-sm text-muted">
        <ShieldOff className="mt-0.5 size-4 shrink-0" /> Never share: {g.never_share?.join(", ")}. Your checklist progress is saved only in this browser.
      </div>
    </div>
  );
}
