import { useState } from "react";
import { Link } from "react-router-dom";
import { PageHeader, StatusBadge } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/primitives";
import { api, errorMessage } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import type { PrivateReport, Status } from "@/types/api";

type TrackResult = { code: string; status: Status; status_label: string; history: PrivateReport["history"] };

export default function Track() {
  const [code, setCode] = useState("");
  const [email, setEmail] = useState("");
  const [res, setRes] = useState<TrackResult | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setErr(""); setRes(null);
    try { setRes((await api.get("/reports/track/", { params: { code, email } })).data); }
    catch (x) { setErr(errorMessage(x)); } finally { setBusy(false); }
  }
  return (
    <div className="mx-auto max-w-xl space-y-6 px-4 py-10 sm:px-6">
      <PageHeader eyebrow="Track a report" title="Check your report's status" description="Use the code you received after submitting and the email you entered. Signed-in users can see reports in their profile." />
      <form onSubmit={submit} className="panel space-y-4 p-6">
        <Field label="Report code" htmlFor="code"><Input id="code" placeholder="R-1A2B3C4D" value={code} onChange={(e) => setCode(e.target.value)} required className="font-mono uppercase" /></Field>
        <Field label="Email" htmlFor="email"><Input id="email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></Field>
        {err && <p role="alert" className="text-sm text-danger">{err}</p>}
        <Button type="submit" loading={busy}>Check status</Button>
      </form>
      {res && (
        <div className="panel space-y-4 p-6">
          <div className="flex items-center justify-between"><span className="font-mono">{res.code}</span><StatusBadge status={res.status} /></div>
          <ol className="space-y-3 border-l border-border pl-4">
            {res.history.map((h, i) => (
              <li key={i}><p className="text-sm font-medium">{h.to_label}</p>{h.note && <p className="text-sm text-muted">{h.note}</p>}<p className="text-[12px] text-muted">{formatDate(h.at)}</p></li>
            ))}
          </ol>
        </div>
      )}
      <p className="text-[13px] text-muted">Lost your code? <Link to="/login" className="text-primary">Create an account</Link> next time to follow reports without one.</p>
    </div>
  );
}
