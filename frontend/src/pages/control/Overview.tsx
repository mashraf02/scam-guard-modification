import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, CircleDashed } from "lucide-react";
import { Link } from "react-router-dom";
import { PageHeader } from "@/components/common";
import { api } from "@/lib/api";
import { isAdmin, useAuth } from "@/store/auth";
import { useCounts } from "./ControlLayout";

type Status = { youtube: { configured: boolean }; ai: { configured: boolean; provider: string; model: string }; malware_scanning: { configured: boolean }; celery: { eager: boolean }; email: { backend: string }; social: { platform: string; name: string; status: string }[] };

export default function Overview() {
  const user = useAuth((s) => s.user);
  const { data: c } = useCounts();
  const { data: s } = useQuery({ queryKey: ["integ-status"], queryFn: () => api.get<Status>("/admin/integrations/status/").then((r) => r.data), enabled: isAdmin(user) });
  const queues = [["reports", "Reports awaiting review"], ["posts", "Posts awaiting review"], ["flags", "Open content flags"], ["news", "News to review"], ["videos", "Videos to review"], ["intelligence", "Intelligence drafts"], ["takedowns", "Removal requests"]] as const;
  const conn = s ? [
    ["AI provider", s.ai.configured, s.ai.configured ? `${s.ai.provider} · ${s.ai.model}` : "Set ANTHROPIC_API_KEY. Features fall back to rules."],
    ["YouTube Data API", s.youtube.configured, s.youtube.configured ? "Connected" : "Set YOUTUBE_API_KEY to discover videos"],
    ["Malware scanning", s.malware_scanning.configured, s.malware_scanning.configured ? "ClamAV connected" : "Set CLAMAV_HOST. Uploads stay private until approved."],
    ["Background jobs", !s.celery.eager, s.celery.eager ? "Running inline (development). Use Redis + Celery in production." : "Celery workers"],
    ["Email delivery", s.email.backend !== "console", s.email.backend === "console" ? "Printing to the server console. Configure SMTP for real delivery." : `Backend: ${s.email.backend}`],
  ] as const : [];
  return (
    <div className="space-y-8">
      <PageHeader eyebrow="Control room" title={`Hello, ${user?.public_name}`} description="What needs attention right now." />
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {queues.map(([k, label]) => (
          <Link key={k} to={k === "takedowns" ? "/control/moderation?type=takedowns" : `/control/moderation?type=${k}`} className="panel p-4 hover:border-primary/40">
            <p className="text-[12.5px] text-muted">{label}</p><p className="mt-1 font-mono text-2xl">{c?.[k] ?? "–"}</p>
          </Link>
        ))}
      </div>
      {isAdmin(user) && s && (
        <section className="space-y-3">
          <h2 className="font-semibold">Connections</h2>
          <div className="panel divide-y divide-border">
            {conn.map(([name, ok, note]) => (
              <div key={name} className="flex items-center gap-3 p-4 text-sm">
                {ok ? <CheckCircle2 className="size-4 text-primary" /> : <CircleDashed className="size-4 text-warning" />}
                <span className="w-44 font-medium">{name}</span><span className="text-muted">{note}</span>
              </div>
            ))}
            {s.social.map((x) => (
              <div key={x.name} className="flex items-center gap-3 p-4 text-sm"><CircleDashed className="size-4 text-muted" /><span className="w-44 font-medium">{x.platform}</span><span className="text-muted">{x.name}: not configured. Collection needs an approved Meta app and Page permissions.</span></div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
