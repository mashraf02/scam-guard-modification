import { motion } from "framer-motion";
import { ArrowUp, BookOpen, Bot, PhoneCall, User } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/primitives";
import { api, errorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";

type Msg = { role: "user" | "assistant"; content: string; sources?: { title: string; url: string }[]; urgent?: boolean; grounded?: boolean; error?: boolean };
const STARTERS = ["Someone asked for my bKash OTP. What should I do?", "How can I tell if a Facebook shop is fake?", "My Facebook account was hacked", "I'm being threatened with leaked photos"];

export default function CyberAid() {
  const [sp] = useSearchParams();
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const conv = useRef<{ conversation?: string; session_key?: string }>({});
  const end = useRef<HTMLDivElement>(null);
  const asked = useRef(false);

  useEffect(() => {
    end.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [msgs, busy]);

  async function send(text: string) {
    const q = text.trim();
    if (!q || busy) return;
    setInput("");
    setMsgs((m) => [...m, { role: "user", content: q }]);
    setBusy(true);
    try {
      const { data } = await api.post("/assistant/", { message: q, ...conv.current });
      conv.current = { conversation: data.conversation, session_key: data.session_key };
      setMsgs((m) => [...m, { role: "assistant", content: data.answer, sources: data.sources, urgent: data.urgent, grounded: data.grounded }]);
    } catch (e) {
      setMsgs((m) => [...m, { role: "assistant", content: errorMessage(e), error: true }]);
    } finally { setBusy(false); }
  }

  useEffect(() => {
    const q = sp.get("q");
    if (q && !asked.current) { asked.current = true; send(q); }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="mx-auto flex min-h-[calc(100dvh-60px)] max-w-3xl flex-col px-4 sm:px-6">
      <header className="flex items-center gap-3 border-b border-border py-5">
        <span className="grid size-10 place-items-center rounded-sg bg-primary/10 text-primary"><Bot className="size-5" /></span>
        <div>
          <h1 className="text-lg font-semibold">CyberAid</h1>
          <p className="text-[12.5px] text-muted">Answers from ScamGuard's reviewed guides. Not a bank, the police or a lawyer.</p>
        </div>
      </header>

      <div className="flex-1 space-y-5 py-6" aria-live="polite">
        {msgs.length === 0 && (
          <div className="space-y-4 py-6">
            <p className="text-center text-sm text-muted">Ask about a scam, what to do after one, or how to stay safe. Bangla or English.</p>
            <div className="grid gap-2 sm:grid-cols-2">
              {STARTERS.map((s) => <button key={s} onClick={() => send(s)} className="panel p-3 text-left text-sm hover:border-primary/40">{s}</button>)}
            </div>
          </div>
        )}
        {msgs.map((m, i) => (
          <motion.div key={i} initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} className={cn("flex gap-3", m.role === "user" && "flex-row-reverse")}>
            <span className={cn("grid size-8 shrink-0 place-items-center rounded-full border border-border", m.role === "assistant" ? "bg-primary/10 text-primary" : "bg-surface-2")}>
              {m.role === "assistant" ? <Bot className="size-4" /> : <User className="size-4" />}
            </span>
            <div className={cn("max-w-[85%] space-y-2", m.role === "user" && "text-right")}>
              {m.urgent && (
                <a href="tel:999" className="flex items-center gap-2 rounded-sg border border-danger/40 bg-danger/10 px-3 py-2 text-left text-sm text-danger"><PhoneCall className="size-4" /> If you're in danger, call 999 now.</a>
              )}
              <div className={cn("inline-block whitespace-pre-line rounded-sg-lg px-4 py-3 text-left text-[14.5px] leading-relaxed",
                m.role === "user" ? "bg-primary text-on-primary" : m.error ? "border border-danger/30 bg-danger/5" : "border border-border bg-surface")}>{m.content}</div>
              {m.sources && m.sources.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {m.sources.map((s, j) => (
                    <Link key={s.url + j} to={s.url} className="inline-flex items-center gap-1 rounded-full border border-border px-2.5 py-1 text-[12px] text-muted hover:border-primary/40 hover:text-foreground">
                      <BookOpen className="size-3" />[{j + 1}] {s.title}
                    </Link>
                  ))}
                </div>
              )}
            </div>
          </motion.div>
        ))}
        {busy && <div className="flex gap-3"><span className="grid size-8 place-items-center rounded-full border border-border bg-primary/10 text-primary"><Bot className="size-4" /></span>
          <span className="flex items-center gap-1 rounded-sg-lg border border-border bg-surface px-4">{[0, 1, 2].map((d) => <span key={d} className="size-1.5 animate-bounce rounded-full bg-muted" style={{ animationDelay: `${d * 120}ms` }} />)}</span></div>}
        <div ref={end} />
      </div>

      <form onSubmit={(e) => { e.preventDefault(); send(input); }} className="sticky bottom-0 border-t border-border bg-background/95 py-4 backdrop-blur">
        <div className="flex items-end gap-2 rounded-sg-lg border border-border bg-surface p-2 focus-within:border-primary/50">
          <Textarea value={input} onChange={(e) => setInput(e.target.value)} rows={1} maxLength={1500} placeholder="Ask CyberAid"
            className="min-h-10 resize-none border-0 bg-transparent focus:ring-0" aria-label="Your question"
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(input); } }} />
          <Button type="submit" size="icon" disabled={!input.trim() || busy} aria-label="Send"><ArrowUp /></Button>
        </div>
        <p className="mt-2 text-center text-[11.5px] text-muted">Never share passwords, OTPs or PINs here. CyberAid can't recover accounts or money.</p>
      </form>
    </div>
  );
}
