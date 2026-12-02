/** Homepage hero, live source marquee, "how it works" and closing call-to-action. */
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { ArrowRight, Brain, Eye, Link2, Megaphone, Search, ShieldCheck } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { PixelField } from "@/features/feed/Pixels";
import { Phone, type Screen } from "@/features/home/Phone";
import { usePlatformNodes } from "@/features/network/data";
import { Legend, SourceNetwork } from "@/features/network/SourceNetwork";
import { api } from "@/lib/api";
import { compact } from "@/lib/utils";
import type { FeedHome } from "@/types/api";

type Src = { platform: string; kind: string; name: string; status: string; enabled: boolean };
export const useSources = () => useQuery({ queryKey: ["public-sources"], queryFn: () => api.get<Src[]>("/sources/").then((r) => r.data), staleTime: 10 * 60_000 });

function useSourceCounts() {
  const { data } = useSources();
  return useMemo(() => {
    const live = (data ?? []).filter((s) => s.enabled && s.status === "active");
    const platforms = (k: string[]) => new Set(live.filter((s) => k.includes(s.kind)).map((s) => s.platform)).size;
    return { ready: !!data, total: live.length, media: platforms(["news", "tv"]), threat: platforms(["threat_intel"]),
      names: Array.from(new Set(live.map((s) => s.platform))) };
  }, [data]);
}

const CYCLE: Screen[] = ["sms", "check", "verdict"];

export function LuxHero({ d }: { d?: FeedHome }) {
  const nav = useNavigate();
  const [q, setQ] = useState("");
  const [i, setI] = useState(0);
  const counts = useSourceCounts();
  useEffect(() => {
    const t = setInterval(() => setI((x) => (x + 1) % CYCLE.length), 3200);
    return () => clearInterval(t);
  }, []);
  const go = () => q.trim() && nav(/^(https?:\/\/)?[\w-]+(\.[\w-]+)+/.test(q.trim()) ? `/check-url?url=${encodeURIComponent(q.trim())}` : `/alerts?q=${encodeURIComponent(q.trim())}`);

  return (
    <section className="ink grain relative overflow-hidden">
      <div className="glow absolute inset-0" />
      <PixelField className="absolute right-0 top-0 h-full w-1/2 opacity-30" cols={24} rows={18} seed={42} />
      <div className="relative mx-auto grid max-w-7xl items-center gap-14 px-4 pb-20 pt-16 sm:px-6 lg:grid-cols-[1.35fr_1fr] lg:pb-28 lg:pt-24">
        <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }} className="min-w-0">
          <p className="glass mb-7 inline-flex items-center gap-2.5 rounded-full px-3.5 py-1.5 text-[12.5px] text-white/85">
            <span className="relative flex size-2"><span className="absolute inline-flex size-full animate-ping rounded-full bg-[var(--sg-secondary)] opacity-70" /><span className="relative size-2 rounded-full bg-[var(--sg-secondary)]" /></span>
            Bangladesh's scam early-warning system · updated every hour
          </p>
          <h1 className="font-display font-semibold text-white [font-size:clamp(2.6rem,5.4vw,4.9rem)] [letter-spacing:-0.035em] [line-height:1]"><span className="sm:whitespace-nowrap">Scammers move fast.</span><br /><span className="bg-gradient-to-r from-[#b9a2ff] via-[#f08fc0] to-[#ffb4a2] bg-clip-text text-transparent">We move first.</span></h1>
          <p className="ink-muted mt-7 max-w-xl text-[18px] leading-relaxed">
            ScamGuard reads Bangladeshi newspapers, TV, YouTube, official advisories and cybersecurity feeds around the clock, so you
            know the trick before it reaches your phone. Check any link, see what's spreading, and warn others.
          </p>
          <form onSubmit={(e) => { e.preventDefault(); go(); }} className="glass mt-9 flex max-w-xl items-center gap-2 rounded-2xl p-2">
            <Search className="ml-2 size-4 shrink-0 text-white/60" />
            <input value={q} onChange={(e) => setQ(e.target.value)} aria-label="Paste a link or search scams"
              placeholder="Paste a suspicious link, or search “bKash”, “job”, “courier”…"
              className="h-11 min-w-0 flex-1 bg-transparent text-[15px] text-white outline-none placeholder:text-white/45" />
            <Button type="submit" size="lg">Check <ArrowRight /></Button>
          </form>
          <dl className="mt-10 grid max-w-xl grid-cols-3 gap-4 sm:gap-6">
            {[[counts.ready ? counts.media : "—", "news & TV outlets watched"], [counts.ready ? counts.threat : "—", "cybersecurity feeds"],
              [d ? compact(d.counts.published) : "—", "alerts published"]].map(([n, l]) => (
              <div key={l as string}><dt className="font-display text-[28px] sm:text-[34px] font-semibold leading-none text-white">{n}</dt><dd className="ink-muted mt-2 text-[12.5px]">{l}</dd></div>
            ))}
          </dl>
        </motion.div>
        <motion.div initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.8, delay: 0.15 }} className="relative">
          <Phone screen={CYCLE[i]} />
          <motion.div key={CYCLE[i]} initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.25 }}
            className="absolute -right-2 bottom-24 z-10 hidden rounded-2xl border border-white/15 bg-[#1b1233]/90 px-4 py-3 text-[12.5px] text-white shadow-xl backdrop-blur sm:block xl:-right-8">
            {CYCLE[i] === "sms" ? "A scam SMS arrives…" : CYCLE[i] === "check" ? "ScamGuard checks it in seconds" : "…and tells you the truth."}
          </motion.div>
          <p className="ink-muted mt-6 text-center text-[11px]">Illustration. The message and link are fictional.</p>
        </motion.div>
      </div>
    </section>
  );
}

export function SourcesMarquee() {
  const { names, ready } = useSourceCounts();
  if (!ready || names.length < 4) return null;
  const row = [...names, ...names];
  return (
    <section className="border-b border-border bg-surface py-5" aria-label="Sources ScamGuard watches">
      <div className="mx-auto flex max-w-7xl items-center gap-6 px-4 sm:px-6">
        <p className="eyebrow shrink-0">Watching now</p>
        <div className="relative min-w-0 flex-1 overflow-hidden [mask-image:linear-gradient(90deg,transparent,#000_8%,#000_92%,transparent)]">
          <div className="marquee gap-10">
            {row.map((n, i) => <span key={i} className="whitespace-nowrap font-display text-[17px] font-semibold tracking-tight text-foreground/55">{n}</span>)}
          </div>
        </div>
        <Link to="/about" className="hidden shrink-0 text-[13px] font-medium text-primary hover:underline sm:block">All sources</Link>
      </div>
    </section>
  );
}

const STEPS = [
  { icon: Eye, k: "Watch", t: "Every hour, everywhere public", d: "Newspapers, TV websites and YouTube channels, BGD e-GOV CIRT advisories, Google News, GDELT and phishing feeds. Only public sources, the legal way." },
  { icon: Brain, k: "Understand", t: "AI that reads Bangla and English", d: "A local classifier separates real scam warnings from ordinary news, sorts them into 32 scam types, and pulls out the platform, the method and the warning signs." },
  { icon: Megaphone, k: "Warn", t: "Alerts you can trust", d: "Every alert links to its source and says how it was published: reported by a source, detected by AI and under review, or verified with evidence." },
];

export function HowItWorks() {
  return (
    <section className="relative overflow-hidden">
      <div className="mx-auto max-w-7xl px-4 py-24 sm:px-6">
        <div className="mb-14 grid gap-6 lg:grid-cols-[1fr_1fr] lg:items-end">
          <div><p className="eyebrow mb-4">What ScamGuard does</p><h2 className="display-lg">Watch. Understand.<br /><span className="ink-gradient">Warn.</span></h2></div>
          <p className="max-w-lg text-[16px] text-muted lg:justify-self-end">No gossip, no invented numbers. Real reports from real sources, sorted and explained, with a link to the original every time.</p>
        </div>
        <div className="grid gap-5 md:grid-cols-3">
          {STEPS.map((s, i) => (
            <motion.div key={s.k} initial={{ opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, amount: 0.4 }}
              transition={{ duration: 0.6, delay: i * 0.12, ease: [0.22, 1, 0.36, 1] }}
              className="shadow-lux group relative overflow-hidden rounded-[22px] border border-border bg-surface p-7">
              <span className="absolute right-6 top-5 font-display text-[64px] font-bold leading-none text-foreground/[0.05]">0{i + 1}</span>
              <span className="grid size-12 place-items-center rounded-2xl bg-gradient-to-br from-[var(--sg-primary)] to-[var(--sg-secondary)] text-white shadow-lg"><s.icon className="size-5" /></span>
              <p className="eyebrow mt-7">{s.k}</p>
              <h3 className="mt-2 font-display text-[22px] font-semibold leading-tight tracking-tight">{s.t}</h3>
              <p className="mt-3 text-[14.5px] leading-relaxed text-muted">{s.d}</p>
            </motion.div>
          ))}
        </div>
      </div>
    </section>
  );
}

export function FinalCta() {
  return (
    <section className="mx-auto max-w-7xl px-4 pb-20 sm:px-6">
      <div className="ink grain relative overflow-hidden rounded-[28px] px-8 py-14 md:px-14">
        <div className="glow absolute inset-0 opacity-80" />
        <PixelField className="absolute right-0 top-0 h-full w-1/2 opacity-40" cols={16} rows={10} seed={77} />
        <div className="relative grid gap-8 md:grid-cols-[1.4fr_1fr] md:items-center">
          <div>
            <ShieldCheck className="size-8 text-[var(--sg-secondary)]" />
            <h2 className="display-lg mt-4 text-white">Before you send money,<br />send us the link.</h2>
            <p className="ink-muted mt-4 max-w-md text-[16px]">It takes ten seconds and it's free. If it's a scam, you'll know. If it's new, you'll help warn everyone else.</p>
          </div>
          <div className="flex flex-col gap-3 md:items-end">
            <Button asChild size="lg" className="w-full md:w-64"><Link to="/check-url"><Link2 />Check a suspicious link</Link></Button>
            <Button asChild size="lg" variant="secondary" className="w-full md:w-64"><Link to="/submit-link">Report a scam post</Link></Button>
          </div>
        </div>
      </div>
    </section>
  );
}


export function NetworkSection() {
  const { nodes } = usePlatformNodes();
  return (
    <section className="ink grain relative overflow-hidden">
      <div className="glow absolute inset-0 opacity-80" />
      <div className="relative mx-auto grid max-w-7xl gap-6 px-4 py-16 sm:px-6 lg:grid-cols-[0.85fr_1.4fr] lg:items-center">
        <div>
          <p className="eyebrow mb-4 !text-[var(--sg-secondary)]">Live source network</p>
          <h2 className="display-lg text-white">Watching all of it,<br />all the time.</h2>
          <p className="ink-muted mt-5 max-w-md text-[16px]">Newspapers, TV, YouTube, Facebook pages, community forums and global phishing feeds, each one a live dot.
            The bright ones are sending what they find to ScamGuard right now.</p>
          <Legend nodes={nodes} className="mt-7 text-white/85" />
          <Button asChild size="lg" className="mt-8"><Link to="/sources">Explore every source <ArrowRight /></Link></Button>
        </div>
        <SourceNetwork className="h-[380px] sm:h-[520px]" />
      </div>
    </section>
  );
}
