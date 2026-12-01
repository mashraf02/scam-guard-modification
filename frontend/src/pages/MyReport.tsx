import { ArrowLeft, FileImage, FileText, Lock, ShieldAlert } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { toast } from "sonner";
import { ErrorState, StatusBadge } from "@/components/common";
import { Skeleton } from "@/components/ui/primitives";
import { api, errorMessage } from "@/lib/api";
import { formatDate, taka } from "@/lib/utils";
import { useReport } from "@/services/queries";

export async function openEvidence(reportId: string, evidenceId: string) {
  try {
    const { data } = await api.get(`/reports/${reportId}/evidence/${evidenceId}/url/`);
    window.open(data.url, "_blank", "noopener");
  } catch (e) { toast.error(errorMessage(e)); }
}

export default function MyReport() {
  const { id } = useParams();
  const { data: r, isLoading, isError } = useReport(id);
  if (isLoading) return <div className="mx-auto max-w-3xl px-4 py-12"><Skeleton className="h-80" /></div>;
  if (isError || !r) return <div className="mx-auto max-w-3xl px-4 py-12"><ErrorState message="This report isn't available." /></div>;
  const rows = [["Category", r.category.name], ["Channel", r.channel_label], ["Date", r.incident_date ? formatDate(r.incident_date) : "Not sure"],
    ["Location", [r.district, r.division].filter(Boolean).join(", ") || "Not shared"], ["Amount lost", r.amount_lost ? `${taka(r.amount_lost)} (self-reported)` : "—"],
    ["Publish redacted story", r.consent_publish ? "Allowed" : "No, private"], ["Show name", r.display_anonymous ? "Anonymous" : "Your display name"]];
  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-10 sm:px-6">
      <Link to="/me" className="inline-flex items-center gap-1.5 text-[13px] text-muted hover:text-foreground"><ArrowLeft className="size-4" /> My reports</Link>
      <header className="space-y-2">
        <div className="flex flex-wrap items-center gap-3"><span className="font-mono text-sm text-muted">{r.code}</span><StatusBadge status={r.status} />
          {r.incident_code && <span className="font-mono text-[12px] text-muted">Grouped under {r.incident_code}</span>}</div>
        <h1 className="text-2xl font-semibold">{r.title}</h1>
        <p className="text-[12.5px] text-muted">Submitted {formatDate(r.created_at)}</p>
      </header>
      <div className="grid gap-6 md:grid-cols-[1.4fr_1fr]">
        <div className="space-y-4">
          <section className="panel p-5"><h2 className="mb-2 text-sm font-semibold">Your description</h2><p className="whitespace-pre-line text-sm text-foreground/90">{r.description}</p></section>
          {r.consent_publish && r.public_summary && (
            <section className="panel-2 p-5"><h2 className="mb-2 text-sm font-semibold">Public version (redacted)</h2><p className="whitespace-pre-line text-sm text-muted">{r.public_summary}</p></section>
          )}
          <section className="panel p-5">
            <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold"><Lock className="size-4 text-muted" /> Private evidence</h2>
            {r.evidence.length === 0 ? <p className="text-sm text-muted">No files attached.</p> : (
              <ul className="space-y-2">
                {r.evidence.map((e) => (
                  <li key={e.id}><button onClick={() => openEvidence(r.id, e.id)} className="panel-2 flex w-full items-center gap-3 px-3 py-2 text-left text-sm hover:border-primary/40">
                    {e.kind === "image" ? <FileImage className="size-4 text-muted" /> : <FileText className="size-4 text-muted" />}
                    <span className="min-w-0 flex-1 truncate">{e.original_name}</span>
                    {e.scan_status === "infected" && <span className="text-danger"><ShieldAlert className="size-4" /></span>}
                  </button></li>
                ))}
              </ul>
            )}
            <p className="mt-2 text-[12px] text-muted">Links expire after 5 minutes. Only you and moderators can open these files.</p>
          </section>
        </div>
        <div className="space-y-4">
          <dl className="panel divide-y divide-border text-sm">
            {rows.map(([k, v]) => <div key={k} className="flex justify-between gap-3 px-4 py-2.5"><dt className="text-muted">{k}</dt><dd className="text-right">{v}</dd></div>)}
            {r.indicator && <div className="flex justify-between gap-3 px-4 py-2.5"><dt className="text-muted">Indicator (private)</dt><dd className="break-all text-right font-mono text-[12.5px]">{r.indicator}</dd></div>}
          </dl>
          <section className="panel p-5">
            <h2 className="mb-3 text-sm font-semibold">Status history</h2>
            <ol className="space-y-3 border-l border-border pl-4">
              {r.history.map((h, i) => <li key={i}><p className="text-sm font-medium">{h.to_label}</p>{h.note && <p className="text-[13px] text-muted">{h.note}</p>}<p className="text-[12px] text-muted">{formatDate(h.at)}</p></li>)}
            </ol>
          </section>
        </div>
      </div>
    </div>
  );
}
