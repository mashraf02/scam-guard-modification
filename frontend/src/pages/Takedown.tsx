import { CheckCircle2 } from "lucide-react";
import { useState } from "react";
import { PageHeader } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Field, Input, Textarea } from "@/components/ui/primitives";
import { api, errorMessage, fieldErrors } from "@/lib/api";

export default function Takedown() {
  const [f, setF] = useState({ name: "", email: "", content_url: "", reason: "" });
  const [errs, setErrs] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [err, setErr] = useState("");
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setErr(""); setErrs({});
    try { await api.post("/takedown/", f); setDone(true); } catch (x) { setErrs(fieldErrors(x)); setErr(errorMessage(x)); } finally { setBusy(false); }
  }
  if (done) return <div className="mx-auto max-w-md px-4 py-16 text-center"><CheckCircle2 className="mx-auto size-10 text-primary" /><h1 className="mt-4 text-2xl font-semibold">Request received</h1><p className="mt-2 text-muted">A moderator will review it and reply by email.</p></div>;
  return (
    <div className="mx-auto max-w-xl space-y-6 px-4 py-10 sm:px-6">
      <PageHeader eyebrow="Correction and removal" title="Request a correction or removal" description="If content on ScamGuard is about you and is inaccurate, or exposes your private information, tell us here." />
      <form onSubmit={submit} className="panel space-y-4 p-6" noValidate>
        <Field label="Your name" htmlFor="n" error={errs.name}><Input id="n" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} required /></Field>
        <Field label="Email" htmlFor="e" error={errs.email}><Input id="e" type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} required /></Field>
        <Field label="Link to the content" htmlFor="u" error={errs.content_url}><Input id="u" type="url" placeholder="https://" value={f.content_url} onChange={(e) => setF({ ...f, content_url: e.target.value })} required /></Field>
        <Field label="What's wrong?" htmlFor="r" error={errs.reason}><Textarea id="r" rows={5} value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} required /></Field>
        {err && !Object.keys(errs).length && <p className="text-sm text-danger">{err}</p>}
        <Button loading={busy}>Send request</Button>
      </form>
    </div>
  );
}
