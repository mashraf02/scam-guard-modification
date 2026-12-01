import { useQuery } from "@tanstack/react-query";
import { PageHeader } from "@/components/common";
import { Skeleton } from "@/components/ui/primitives";
import { api } from "@/lib/api";

type Row = { at: string; actor: string | null; action: string; target_type: string; target_id: string; meta: Record<string, unknown>; ip: string };

export default function Audit() {
  const { data, isLoading } = useQuery({ queryKey: ["audit"], queryFn: () => api.get<Row[]>("/admin/audit/").then((r) => r.data) });
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Audit log" title="Who did what, and when" description="Moderation decisions, evidence access, configuration changes and publishing. The log is append-only." />
      {isLoading ? <Skeleton className="h-96" /> : (
        <div className="panel overflow-x-auto">
          <table className="w-full min-w-[720px] text-left text-[13px]">
            <thead className="border-b border-border text-muted"><tr>{["When", "Who", "Action", "Target", "Details", "IP"].map((h) => <th key={h} className="px-3 py-2 font-medium">{h}</th>)}</tr></thead>
            <tbody className="divide-y divide-border">
              {data?.map((r, i) => (
                <tr key={i}>
                  <td className="whitespace-nowrap px-3 py-2 text-muted">{new Date(r.at).toLocaleString("en-GB")}</td>
                  <td className="px-3 py-2">{r.actor || "system"}</td>
                  <td className="px-3 py-2 font-mono text-[12px]">{r.action}</td>
                  <td className="px-3 py-2 text-muted">{r.target_type}{r.target_id && <span className="font-mono text-[11px]"> {r.target_id.slice(0, 8)}</span>}</td>
                  <td className="max-w-xs truncate px-3 py-2 font-mono text-[11px] text-muted" title={JSON.stringify(r.meta)}>{Object.keys(r.meta).length ? JSON.stringify(r.meta) : ""}</td>
                  <td className="px-3 py-2 font-mono text-[11px] text-muted">{r.ip}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
