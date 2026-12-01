import { zodResolver } from "@hookform/resolvers/zod";
import { Check, CheckCircle2, FileUp, Lock, Paperclip, X } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import { Checkbox, Field, Input, Select, Textarea } from "@/components/ui/primitives";
import { api, errorMessage, fieldErrors } from "@/lib/api";
import { CHANNELS, cn, DIVISIONS } from "@/lib/utils";
import { useCategories } from "@/services/queries";
import { useAuth } from "@/store/auth";

const schema = z.object({
  category: z.string().min(1, "Choose the type of scam"),
  title: z.string().trim().min(6, "Add a short title (at least 6 characters)").max(160),
  description: z.string().trim().min(30, "Describe what happened in a few sentences (30+ characters)").max(8000),
  incident_date: z.string().optional(),
  channel: z.string().min(1),
  division: z.string().optional(),
  district: z.string().max(40).optional(),
  location_note: z.string().max(120).optional(),
  amount_lost: z.string().optional().refine((v) => !v || (!isNaN(Number(v)) && Number(v) >= 0), "Enter a number"),
  indicator: z.string().max(300).optional(),
  display_anonymous: z.boolean(),
  consent_publish: z.boolean(),
  consent_processing: z.literal(true, { errorMap: () => ({ message: "You need to agree before submitting" }) }),
  guest_email: z.string().email("Enter a valid email").optional().or(z.literal("")),
  website: z.string().max(0).optional(),
});
type FormData = z.infer<typeof schema>;

const STEPS = [
  { title: "What happened", fields: ["category", "title", "description", "incident_date", "channel"] },
  { title: "Details", fields: ["division", "district", "location_note", "amount_lost", "indicator"] },
  { title: "Evidence and privacy", fields: ["display_anonymous", "consent_publish", "consent_processing", "guest_email"] },
] as const;
const MAX = 5;

export default function ReportScam() {
  const [sp] = useSearchParams();
  const user = useAuth((s) => s.user);
  const { data: cats } = useCategories();
  const [step, setStep] = useState(0);
  const [files, setFiles] = useState<File[]>([]);
  const [done, setDone] = useState<{ code: string; id: string } | null>(null);
  const { register, handleSubmit, trigger, formState: { errors, isSubmitting }, setError, getValues } = useForm<FormData>({
    resolver: zodResolver(schema),
    defaultValues: { category: sp.get("category") || "", channel: "phone", display_anonymous: true, consent_publish: false, consent_processing: false as unknown as true },
  });

  async function next() {
    if (await trigger(STEPS[step].fields as unknown as (keyof FormData)[])) setStep((s) => s + 1);
  }
  function pick(e: React.ChangeEvent<HTMLInputElement>) {
    const picked = Array.from(e.target.files || []).filter((f) => {
      const limit = f.type.startsWith("video") ? 40 : f.type === "application/pdf" ? 10 : 8;
      if (f.size > limit * 1024 * 1024) { toast.error(`${f.name} is larger than ${limit} MB`); return false; }
      return true;
    });
    setFiles((prev) => [...prev, ...picked].slice(0, MAX));
    e.target.value = "";
  }

  async function onSubmit(v: FormData) {
    if (!user && !v.guest_email) return setError("guest_email", { message: "Add an email for status updates, or sign in" });
    const form = new FormData();
    Object.entries(v).forEach(([k, val]) => { if (val !== undefined && val !== "") form.append(k, String(val)); });
    files.forEach((f) => form.append("uploads", f));
    try {
      const { data } = await api.post("/reports/", form);
      setDone({ code: data.code, id: data.id });
      window.scrollTo(0, 0);
    } catch (err) {
      const fe = fieldErrors(err);
      Object.entries(fe).forEach(([k, m]) => setError(k as keyof FormData, { message: m }));
      const first = STEPS.findIndex((s) => s.fields.some((f) => fe[f]));
      if (first >= 0) setStep(first);
      toast.error(errorMessage(err));
    }
  }

  if (done) {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center sm:px-6">
        <CheckCircle2 className="mx-auto size-12 text-primary" />
        <h1 className="mt-4 text-2xl font-semibold">Report received</h1>
        <p className="mt-2 text-muted">Thank you. A moderator will review it. Nothing is public until it's reviewed{getValues("consent_publish") ? "" : ", and this report stays private because you didn't allow publishing"}.</p>
        <div className="panel mx-auto mt-6 max-w-xs p-4">
          <p className="eyebrow">Your report code</p>
          <p className="mt-1 font-mono text-2xl font-medium tracking-wider">{done.code}</p>
        </div>
        <div className="mt-6 flex flex-wrap justify-center gap-2">
          {user ? <Button asChild><Link to={`/me/reports/${done.id}`}>Track this report</Link></Button> : <Button asChild><Link to="/track">Track with your code</Link></Button>}
          <Button asChild variant="secondary"><Link to="/recovery">Open recovery center</Link></Button>
        </div>
        <p className="mt-6 text-[13px] text-muted">If money was taken, call your provider now: bKash 16247 · Nagad 16167 · Rocket 16216. For danger, call 999.</p>
      </div>
    );
  }

  return (
    <div className="mx-auto grid max-w-6xl gap-10 px-4 py-10 sm:px-6 lg:grid-cols-[1fr_320px]">
      <form onSubmit={handleSubmit(onSubmit)} className="min-w-0 space-y-6" noValidate>
        <header className="space-y-2">
          <p className="eyebrow">Report a scam</p>
          <h1 className="text-3xl font-semibold">Tell us what happened</h1>
          <p className="text-muted">Your report is private by default. You choose whether a redacted version can be published to warn others.</p>
        </header>
        <ol className="flex gap-2" aria-label="Progress">
          {STEPS.map((s, i) => (
            <li key={s.title} className="flex-1">
              <div className={cn("h-1 rounded-full", i <= step ? "bg-primary" : "bg-surface-2")} />
              <p className={cn("mt-2 text-[12.5px]", i === step ? "font-medium text-foreground" : "text-muted")} aria-current={i === step ? "step" : undefined}>{i + 1}. {s.title}</p>
            </li>
          ))}
        </ol>

        <input type="text" tabIndex={-1} autoComplete="off" className="hidden" aria-hidden {...register("website")} />

        <div className={cn("panel space-y-5 p-6", step !== 0 && "hidden")}>
          <Field label="Type of scam" htmlFor="category" error={errors.category?.message}>
            <Select id="category" {...register("category")} aria-invalid={!!errors.category}>
              <option value="">Choose a category</option>{cats?.map((c) => <option key={c.slug} value={c.slug}>{c.name}</option>)}
            </Select>
          </Field>
          <Field label="Short title" htmlFor="title" error={errors.title?.message} hint="e.g. Caller pretending to be bKash support asked for my OTP">
            <Input id="title" {...register("title")} aria-invalid={!!errors.title} maxLength={160} />
          </Field>
          <Field label="What happened?" htmlFor="description" error={errors.description?.message} hint="Step by step: who contacted you, what they said, what you did. Bangla or English is fine.">
            <Textarea id="description" rows={7} {...register("description")} aria-invalid={!!errors.description} />
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="How did they contact you?" htmlFor="channel">
              <Select id="channel" {...register("channel")}>{Object.entries(CHANNELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}</Select>
            </Field>
            <Field label="When did it happen?" htmlFor="incident_date" optional hint="Leave empty if you're not sure">
              <Input id="incident_date" type="date" max={new Date().toISOString().slice(0, 10)} {...register("incident_date")} />
            </Field>
          </div>
        </div>

        <div className={cn("panel space-y-5 p-6", step !== 1 && "hidden")}>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Division" htmlFor="division" optional>
              <Select id="division" {...register("division")}><option value="">Prefer not to say</option>{DIVISIONS.map((d) => <option key={d}>{d}</option>)}</Select>
            </Field>
            <Field label="District" htmlFor="district" optional><Input id="district" {...register("district")} /></Field>
          </div>
          <Field label="Approximate location" htmlFor="location_note" optional hint="General area only, e.g. 'bus from Gabtoli'. Never your home address.">
            <Input id="location_note" {...register("location_note")} />
          </Field>
          <Field label="Amount lost (৳)" htmlFor="amount_lost" optional error={errors.amount_lost?.message} hint="Shown only as a self-reported figure in statistics">
            <Input id="amount_lost" inputMode="decimal" {...register("amount_lost")} aria-invalid={!!errors.amount_lost} />
          </Field>
          <Field label="Scammer's number, link or account" htmlFor="indicator" optional
            hint="Private. Moderators use it to group duplicate reports. It is never published automatically.">
            <div className="relative"><Lock className="pointer-events-none absolute left-3 top-3 size-4 text-muted" /><Input id="indicator" className="pl-9" {...register("indicator")} /></div>
          </Field>
        </div>

        <div className={cn("space-y-4", step !== 2 && "hidden")}>
          <div className="panel space-y-3 p-6">
            <p className="flex items-center gap-2 font-medium"><Paperclip className="size-4" /> Evidence <span className="text-[12px] font-normal text-muted">Optional · up to {MAX} files · stored privately</span></p>
            <p className="text-[13px] text-muted">Screenshots, transaction slips, short videos or PDFs. Only you and moderators can open them. Every access is logged.</p>
            {files.length > 0 && (
              <ul className="space-y-1.5">
                {files.map((f, i) => (
                  <li key={i} className="panel-2 flex items-center justify-between gap-3 px-3 py-2 text-sm">
                    <span className="truncate">{f.name}</span>
                    <button type="button" onClick={() => setFiles(files.filter((_, j) => j !== i))} aria-label={`Remove ${f.name}`} className="text-muted hover:text-danger"><X className="size-4" /></button>
                  </li>
                ))}
              </ul>
            )}
            <label className={cn("flex cursor-pointer items-center justify-center gap-2 rounded-sg border border-dashed border-border p-5 text-sm text-muted hover:border-primary/50", files.length >= MAX && "pointer-events-none opacity-50")}>
              <FileUp className="size-4" /> Add files
              <input type="file" multiple hidden accept="image/jpeg,image/png,image/webp,image/gif,video/mp4,video/webm,video/quicktime,application/pdf" onChange={pick} />
            </label>
          </div>
          <div className="panel space-y-3 p-6">
            <Checkbox {...register("consent_publish")} label="Allow ScamGuard to publish a redacted version to warn others"
              description="Moderators remove names, numbers and other personal details first. Evidence is never published." />
            <Checkbox {...register("display_anonymous")} label="Show me as Anonymous if it's published" />
            <Checkbox {...register("consent_processing")} aria-invalid={!!errors.consent_processing}
              label={<>I agree to ScamGuard processing this report as described in the <Link to="/legal/privacy" className="text-primary" target="_blank">privacy policy</Link></>}
              description="Required. We use it to review the report, group duplicates and produce anonymised statistics." />
            {errors.consent_processing && <p className="text-[12.5px] text-danger">{errors.consent_processing.message}</p>}
          </div>
          {!user && (
            <div className="panel p-6">
              <Field label="Email for status updates" htmlFor="guest_email" error={errors.guest_email?.message}
                hint={<>Private. Or <Link to="/login?next=/report" className="text-primary">sign in</Link> to follow it from your profile.</>}>
                <Input id="guest_email" type="email" {...register("guest_email")} aria-invalid={!!errors.guest_email} />
              </Field>
            </div>
          )}
        </div>

        <div className="flex items-center justify-between">
          <Button type="button" variant="ghost" onClick={() => setStep((s) => s - 1)} className={cn(step === 0 && "invisible")}>Back</Button>
          {step < STEPS.length - 1
            ? <Button type="button" onClick={next}>Continue</Button>
            : <Button type="submit" loading={isSubmitting}><Check /> Submit report</Button>}
        </div>
      </form>

      <aside className="space-y-4 lg:sticky lg:top-24 lg:self-start">
        <div className="panel space-y-3 p-5 text-sm">
          <h2 className="font-semibold">What happens next</h2>
          <ol className="space-y-2 text-muted">
            <li>1. A moderator reviews your report.</li>
            <li>2. Duplicate reports about the same incident are grouped.</li>
            <li>3. If you allowed it, a redacted version is published with a clear status label.</li>
            <li>4. You get updates in your profile or by email.</li>
          </ol>
        </div>
        <div className="rounded-sg border border-warning/30 bg-warning/5 p-5 text-sm">
          <p className="font-medium text-warning">Never include</p>
          <p className="mt-1 text-muted">Your passwords, PINs, OTPs or full card numbers. ScamGuard will never ask for them.</p>
        </div>
        <p className="px-1 text-[12.5px] text-muted">ScamGuard can't recover money or accounts, and a report here is not a police complaint. For that, file a GD at your police station.</p>
      </aside>
    </div>
  );
}
