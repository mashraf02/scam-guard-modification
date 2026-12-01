/** Illustrative phone mockups used by the homepage hero and story. All content is fictional. */
import { AnimatePresence, motion } from "framer-motion";
import { AlertOctagon, CheckCircle2, Link2, Loader2, ShieldCheck } from "lucide-react";
import { PixelShield } from "@/features/feed/Pixels";
import { cn } from "@/lib/utils";

export type Screen = "sms" | "check" | "verdict" | "safe";
const FAKE_LINK = "bkash-verify.example";

export function Phone({ screen, className }: { screen: Screen; className?: string }) {
  return (
    <div className={cn("relative mx-auto w-[290px] select-none", className)} aria-hidden>
      <div className="absolute -inset-10 rounded-full bg-[radial-gradient(closest-side,color-mix(in_srgb,var(--sg-primary)_45%,transparent),transparent)] blur-2xl" />
      <div className="relative rounded-[46px] bg-[#0b0816] p-[10px] shadow-[0_40px_80px_-30px_rgba(20,8,60,.75),inset_0_0_0_1.5px_rgba(255,255,255,.14)]">
        <div className="relative h-[560px] overflow-hidden rounded-[37px] bg-[#f7f5fb] text-[#160f2e]">
          <div className="flex items-center justify-between px-6 pb-1 pt-3 text-[11px] font-semibold">
            <span>21:42</span><span className="h-5 w-24 rounded-full bg-[#0b0816]" /><span>4G ▮▮▮</span>
          </div>
          <AnimatePresence mode="wait">
            <motion.div key={screen} initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -10 }}
              transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }} className="absolute inset-x-0 bottom-0 top-9">
              {screen === "sms" && <Sms />}
              {screen === "check" && <Check />}
              {screen === "verdict" && <Verdict />}
              {screen === "safe" && <Safe />}
            </motion.div>
          </AnimatePresence>
        </div>
      </div>
    </div>
  );
}

function Sms() {
  return (
    <div className="flex h-full flex-col">
      <div className="border-b border-black/5 px-5 py-3 text-center">
        <div className="mx-auto mb-1 grid size-10 place-items-center rounded-full bg-[#e8e3f3] text-[13px] font-bold">BK</div>
        <p className="text-[12.5px] font-semibold">BKASH-ALERT</p><p className="text-[10.5px] text-black/45">Text message · now</p>
      </div>
      <div className="flex-1 space-y-2 p-4">
        <motion.div initial={{ scale: 0.9, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} transition={{ delay: 0.2 }}
          className="max-w-[88%] rounded-[18px] rounded-bl-md bg-[#e9e6f0] px-3.5 py-2.5 text-[13px] leading-snug">
          প্রিয় গ্রাহক, আপনার অ্যাকাউন্ট ২৪ ঘণ্টার মধ্যে বন্ধ হয়ে যাবে। এখনই ভেরিফাই করুন:{" "}
          <span className="font-medium text-[#3b62d6] underline">{FAKE_LINK}</span>
        </motion.div>
        <p className="pl-1 text-[10px] text-black/40">Delivered</p>
      </div>
    </div>
  );
}

function AppBar() {
  return (
    <div className="flex items-center gap-2 border-b border-black/5 px-5 py-3">
      <PixelShield className="h-5 w-[18px]" /><span className="font-display text-[14px] font-bold tracking-tight">ScamGuard</span>
    </div>
  );
}

function Check() {
  return (
    <div className="h-full">
      <AppBar />
      <div className="space-y-3 p-5">
        <p className="font-display text-[19px] font-semibold leading-tight">Check a link</p>
        <div className="flex items-center gap-2 rounded-xl border border-black/10 bg-white px-3 py-2.5 text-[12.5px]"><Link2 className="size-3.5 text-black/40" />{FAKE_LINK}</div>
        <div className="space-y-2 rounded-xl bg-white p-3 text-[11.5px] shadow-sm">
          {["Phishing & malware feeds", "Look-alike brand names", "Scam alerts in the news"].map((t, i) => (
            <motion.p key={t} initial={{ opacity: 0, x: -6 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.25 + i * 0.35 }} className="flex items-center gap-2">
              <Loader2 className="size-3.5 animate-spin text-[var(--sg-primary)]" />{t}
            </motion.p>
          ))}
        </div>
      </div>
    </div>
  );
}

function Verdict() {
  return (
    <div className="h-full">
      <AppBar />
      <div className="space-y-3 p-5">
        <motion.div initial={{ scale: 0.92 }} animate={{ scale: 1 }} className="rounded-2xl bg-[#c8283f] p-4 text-white">
          <AlertOctagon className="mb-2 size-6" /><p className="font-display text-[22px] font-bold leading-none">Dangerous</p>
          <p className="mt-1.5 text-[12px] opacity-90">Don't open it. Don't enter your PIN or OTP.</p>
        </motion.div>
        {["Brand name inside a look-alike domain", "Urgent “account will be blocked” threat", "Matches a phishing pattern in recent alerts"].map((t, i) => (
          <motion.p key={t} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.15 + i * 0.15 }}
            className="flex gap-2 rounded-xl bg-white px-3 py-2.5 text-[11.5px] shadow-sm"><span className="mt-1 size-1.5 shrink-0 rounded-full bg-[#c8283f]" />{t}</motion.p>
        ))}
      </div>
    </div>
  );
}

function Safe() {
  return (
    <div className="h-full">
      <AppBar />
      <div className="flex flex-col items-center p-6 pt-10 text-center">
        <motion.div initial={{ scale: 0.6, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} transition={{ type: "spring", stiffness: 260, damping: 18 }}
          className="grid size-20 place-items-center rounded-full bg-[color-mix(in_srgb,var(--sg-primary)_14%,white)]">
          <ShieldCheck className="size-10 text-[var(--sg-primary)]" />
        </motion.div>
        <p className="mt-5 font-display text-[21px] font-bold leading-tight">You're safe.</p>
        <p className="mt-1.5 text-[12.5px] text-black/55">And the link is now with our moderators, so the next person gets warned.</p>
        <div className="mt-5 flex items-center gap-2 rounded-xl bg-white px-4 py-2.5 text-[12px] shadow-sm"><CheckCircle2 className="size-4 text-[var(--sg-primary)]" />Report received</div>
      </div>
    </div>
  );
}
