/** "One evening in Dhaka": a scroll-driven illustrative story that shows what ScamGuard does for you. */
import { motion, useInView } from "framer-motion";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Phone, type Screen } from "@/features/home/Phone";

const CHAPTERS: { time: string; title: string; body: string; screen: Screen }[] = [
  { time: "21:42", screen: "sms", title: "A message that sounds urgent.",
    body: "Rafi gets an SMS that looks like it's from his mobile wallet: his account will be blocked in 24 hours unless he verifies now. There's a link." },
  { time: "21:43", screen: "check", title: "He pauses, and asks ScamGuard first.",
    body: "Instead of tapping, he pastes the link into ScamGuard. It's compared with phishing and malware feeds, look-alike brand names, and the scam alerts ScamGuard has collected from Bangladeshi news and official advisories." },
  { time: "21:43", screen: "verdict", title: "The answer takes seconds.",
    body: "Dangerous. A wallet brand hidden inside a fake domain, a classic “account blocked” threat, the same pattern seen in recent alerts. Rafi now knows exactly what this is." },
  { time: "21:45", screen: "safe", title: "He's safe, and so is the next person.",
    body: "Rafi submits the link. A moderator reviews it, and once confirmed it joins ScamGuard's alerts, so the next person who receives that SMS is warned before they tap." },
];

function Chapter({ c, i, active, onActive }: { c: (typeof CHAPTERS)[number]; i: number; active: boolean; onActive: (i: number) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  const inView = useInView(ref, { margin: "-45% 0px -45% 0px" });
  useEffect(() => { if (inView) onActive(i); }, [inView, i, onActive]);
  return (
    <div ref={ref} className="flex min-h-[70vh] flex-col justify-center py-10 lg:min-h-[85vh]">
      <motion.div animate={{ opacity: active ? 1 : 0.32, x: active ? 0 : -6 }} transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}>
        <p className="mb-4 flex items-center gap-3 font-mono text-[12px] tracking-widest text-[var(--sg-secondary)]">
          <span>0{i + 1}</span><span className="h-px w-10 bg-current opacity-50" /><span>{c.time}</span>
        </p>
        <h3 className="display-lg max-w-xl text-white">{c.title}</h3>
        <p className="ink-muted mt-5 max-w-lg text-[17px] leading-relaxed">{c.body}</p>
      </motion.div>
      <div className="mt-10 lg:hidden"><Phone screen={c.screen} className="scale-90" /></div>
    </div>
  );
}

export function Story() {
  const [active, setActive] = useState(0);
  return (
    <section className="ink grain relative overflow-clip" aria-labelledby="story-title">
      <div className="glow absolute inset-0 opacity-70" />
      <div className="relative mx-auto max-w-7xl px-4 pt-24 sm:px-6">
        <p className="eyebrow mb-4 !text-[var(--sg-secondary)]">How ScamGuard keeps you safe</p>
        <h2 id="story-title" className="display-xl max-w-4xl text-white">One evening<br />in Dhaka.</h2>
        <p className="ink-muted mt-5 max-w-xl text-[16px]">An illustrative story, not a real case. It shows what happens when you check before you tap.</p>
        <div className="grid gap-10 lg:grid-cols-[1.05fr_1fr]">
          <div>{CHAPTERS.map((c, i) => <Chapter key={i} c={c} i={i} active={i === active} onActive={setActive} />)}</div>
          <div className="hidden lg:block">
            <div className="sticky top-[12vh] flex h-[76vh] items-center justify-center">
              <Phone screen={CHAPTERS[active].screen} />
              <div className="absolute bottom-0 flex gap-2">{CHAPTERS.map((_, i) => (
                <span key={i} className={`h-1 rounded-full transition-all duration-500 ${i === active ? "w-8 bg-[var(--sg-secondary)]" : "w-3 bg-white/25"}`} />))}</div>
            </div>
          </div>
        </div>
        <div className="flex flex-col items-start gap-4 border-t border-white/10 py-14 sm:flex-row sm:items-center sm:justify-between">
          <p className="font-display text-[24px] font-semibold text-white">Got a message like Rafi's right now?</p>
          <div className="flex gap-3">
            <Button asChild size="lg"><Link to="/check-url">Check a link</Link></Button>
            <Button asChild size="lg" variant="ghost" className="text-white hover:bg-white/10"><Link to="/submit-link">Report it</Link></Button>
          </div>
        </div>
      </div>
    </section>
  );
}
