import { AlertOctagon, CheckCircle2, Flag, ImageUp, Info, Link2, Mail, MessageSquareText, ShieldAlert } from "lucide-react";
import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { AiLabel, PageHeader } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input, Segmented, Textarea } from "@/components/ui/primitives";
import { api, errorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";
import { useAIStatus } from "@/services/queries";
import type { Analysis } from "@/types/api";

type Mode = "text" | "url" | "email" | "screenshot";
const LEVEL = {
  high: { label: "High risk", tone: "text-danger", ring: "border-danger/40 bg-danger/5", icon: AlertOctagon },
  medium: { label: "Some warning signs", tone: "text-warning", ring: "border-warning/40 bg-warning/5", icon: ShieldAlert },
  low: { label: "No common warning signs found", tone: "text-secondary", ring: "border-secondary/40 bg-secondary/5", icon: CheckCircle2 },
};
const SEV: Record<string, string> = { high: "bg-danger", medium: "bg-warning", low: "bg-muted", info: "bg-secondary", ai: "bg-secondary" };

function Highlighted({ text, signals }: { text: string; signals: Analysis["signals"] }) {
  const marks = new Array(text.length).fill(-1);
  signals.forEach((s, si) => s.spans.forEach(([a, b]) => { for (let i = a; i < b && i < text.length; i++) if (marks[i] === -1) marks[i] = si; }));
  const parts: { t: string; s: number }[] = [];
  let start = 0;
  for (let i = 1; i <= text.length; i++) if (i === text.length || marks[i] !== marks[start]) { parts.push({ t: text.slice(start, i), s: marks[start] }); start = i; }
  return (
    <p className="whitespace-pre-wrap rounded-sg border border-border bg-background/40 p-4 text-[14.5px] leading-7">
      {parts.map((p, i) => p.s === -1 ? <span key={i}>{p.t}</span> : (
        <mark key={i} title={signals[p.s].label} className="rounded bg-danger/20 px-0.5 text-foreground underline decoration-danger decoration-2 underline-offset-4">{p.t}</mark>
      ))}
    </p>
  );
}

export default function Analyzer() {
  const loc = useLocation() as { state?: { text?: string } };
  const { data: status } = useAIStatus();
  const [mode, setMode] = useState<Mode>("text");
  const [content, setContent] = useState(loc.state?.text || "");
  const [file, setFile] = useState<File | null>(null);
  const [res, setRes] = useState<Analysis | null>(null);
  const [analysed, setAnalysed] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    if (mode === "screenshot" ? !file : !content.trim()) return setErr(mode === "screenshot" ? "Choose a screenshot first." : "Paste something to check first.");
    setBusy(true);
    try {
      let data: Analysis;
      if (mode === "screenshot") {
        const f = new FormData(); f.append("input_type", "screenshot"); f.append("file", file!);
        data = (await api.post("/ai/analyze/", f)).data;
        setAnalysed(data.extracted_text || "");
      } else {
        data = (await api.post("/ai/analyze/", { input_type: mode, content })).data;
        setAnalysed(content);
      }
      setRes(data);
    } catch (x) { setErr(errorMessage(x)); setRes(null); } finally { setBusy(false); }
  }

  const L = res ? LEVEL[res.risk_level] : null;
  return (
    <div className="mx-auto max-w-6xl space-y-8 px-4 py-10 sm:px-6">
      <PageHeader eyebrow="AI scam analyzer" title="Check a message before you act on it"
        description="Paste an SMS, Messenger or WhatsApp message, an email or a link. We look for patterns common in scams and explain what we found." />
      <div className="grid items-start gap-6 lg:grid-cols-[1fr_1.1fr]">
        <form onSubmit={run} className="panel space-y-4 p-5" noValidate>
          <Segmented label="Input type" value={mode} onChange={(m) => { setMode(m); setErr(""); }} options={[
            { value: "text", label: "Message" }, { value: "url", label: "Link" }, { value: "email", label: "Email" }, { value: "screenshot", label: "Screenshot" }]} />
          {mode === "url" ? (
            <div className="relative"><Link2 className="pointer-events-none absolute left-3 top-3 size-4 text-muted" />
              <Input className="pl-9" placeholder="https://…" value={content} onChange={(e) => setContent(e.target.value)} aria-label="Link to check" /></div>
          ) : mode === "screenshot" ? (
            status?.ocr_available ? (
              <label className="flex cursor-pointer flex-col items-center gap-2 rounded-sg border border-dashed border-border p-8 text-sm text-muted hover:border-primary/50">
                <ImageUp className="size-6" />{file ? file.name : "Choose a screenshot (PNG or JPG)"}
                <input type="file" accept="image/png,image/jpeg,image/webp" hidden onChange={(e) => setFile(e.target.files?.[0] || null)} />
              </label>
            ) : (
              <p className="rounded-sg border border-border bg-surface-2 p-4 text-sm text-muted">Screenshot reading isn't switched on yet. Type or paste the message text instead.</p>
            )
          ) : (
            <Textarea rows={10} value={content} onChange={(e) => setContent(e.target.value)} maxLength={5000}
              placeholder={mode === "email" ? "Paste the email, including the From: line if you can" : "Paste the message. Bangla and English both work."}
              aria-label="Content to check" />
          )}
          {mode === "screenshot" && <p className="text-[12.5px] text-warning">Cover your own account numbers and personal details before uploading.</p>}
          {err && <p role="alert" className="text-sm text-danger">{err}</p>}
          <div className="flex items-center justify-between gap-3">
            <span className="flex items-center gap-1.5 text-[12px] text-muted">{mode === "text" ? <MessageSquareText className="size-3.5" /> : mode === "email" ? <Mail className="size-3.5" /> : <Link2 className="size-3.5" />}
              {status?.ai_available ? "Rule checks + AI review" : "Rule-based checks"} · only a redacted excerpt is stored</span>
            <Button type="submit" loading={busy} disabled={mode === "screenshot" && !status?.ocr_available}>Analyze</Button>
          </div>
        </form>

        <section aria-live="polite" className="space-y-4">
          {!res ? (
            <div className="panel-2 flex h-full min-h-72 flex-col justify-center gap-3 p-6 text-sm text-muted">
              <p className="font-medium text-foreground">What we look for</p>
              <ul className="space-y-1.5">
                <li>• Requests for OTPs, PINs or passwords</li><li>• Pressure, threats and secrecy</li><li>• Advance fees and "sent by mistake" refunds</li>
                <li>• Look-alike, shortened or unusual links</li><li>• People pretending to be bKash, Nagad, banks or Facebook</li>
              </ul>
            </div>
          ) : (
            <>
              <div className={cn("rounded-sg-lg border p-5", L!.ring)}>
                <div className="flex items-center gap-3">
                  {(() => { const Icon = L!.icon; return <Icon className={cn("size-7", L!.tone)} />; })()}
                  <div><p className={cn("text-lg font-semibold", L!.tone)}>{L!.label}</p><p className="text-[12.5px] text-muted">Signal score {res.score}/100</p></div>
                  {res.ai_generated && <span className="ml-auto"><AiLabel model={res.model} at={res.analyzed_at} /></span>}
                </div>
                <p className="mt-3 text-sm">{res.explanation}</p>
                {res.ai_note && <p className="mt-2 text-[12.5px] text-muted">{res.ai_note}</p>}
              </div>
              {analysed && res.signals.some((s) => s.spans.length) && <Highlighted text={analysed} signals={res.signals} />}
              {res.signals.length > 0 && (
                <div className="panel divide-y divide-border">
                  {res.signals.map((s, i) => (
                    <div key={i} className="flex gap-3 p-3.5">
                      <span className={cn("mt-1.5 size-2 shrink-0 rounded-full", SEV[s.severity] || "bg-muted")} />
                      <div><p className="text-sm font-medium">{s.label}</p><p className="text-[13px] text-muted">{s.detail}</p></div>
                    </div>
                  ))}
                </div>
              )}
              <div className="panel space-y-2 p-5">
                <h2 className="font-semibold">What to do</h2>
                <ul className="space-y-2 text-sm">{res.recommended_actions.map((a) => <li key={a} className="flex gap-2"><CheckCircle2 className="mt-0.5 size-4 shrink-0 text-primary" />{a}</li>)}</ul>
                <div className="flex flex-wrap gap-2 pt-2">
                  {res.potential_category && <Button asChild variant="secondary" size="sm"><Link to={`/scams/${res.potential_category.slug}`}>How {res.potential_category.name} works</Link></Button>}
                  <Button asChild size="sm"><Link to={`/report${res.potential_category ? `?category=${res.potential_category.slug}` : ""}`}><Flag /> Report it</Link></Button>
                </div>
              </div>
              <p className="flex gap-2 text-[12.5px] text-muted"><Info className="mt-0.5 size-4 shrink-0" />{res.limitations}</p>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
