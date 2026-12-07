import { useQuery } from "@tanstack/react-query";
import { ArrowDownRight, ArrowUpRight, CheckCircle2, CircleDashed } from "lucide-react";
import { Link } from "react-router-dom";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { PageHeader } from "@/components/common";
import { Badge, Skeleton } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { chartAxis, chartTooltip } from "@/lib/chart";
import { cn, compact, taka } from "@/lib/utils";
import { useStats, useTrends } from "@/services/queries";
import { isAdmin, useAuth } from "@/store/auth";
import { useCounts } from "./ControlLayout";
import type { Connector } from "./Sources";

type Status = { youtube: { configured: boolean }; ai: { configured: boolean; provider: string; model: string }; malware_scanning: { configured: boolean }; celery: { eager: boolean }; email: { backend: string }; social: { platform: string; name: string; status: string }[] };

const QUEUES = [
  ["reports", "Reports awaiting review"], ["posts", "Posts awaiting review"], ["flags", "Open content flags"],
  ["news", "News to review"], ["videos", "Videos to review"], ["intelligence", "Intelligence drafts"],
  ["takedowns", "Removal requests"],
] as const;

function Kpi({ label, value, note, tone, delta }: { label: string; value: string; note?: string; tone?: "primary" | "warning"; delta?: number | null }) {
  return (
    <div className="panel p-4">
      <p className="text-[12.5px] text-muted">{label}</p>
      <div className="mt-1 flex items-baseline gap-2">
        <p className={cn("font-mono text-2xl", tone === "primary" && "text-primary", tone === "warning" && "text-warning")}>{value}</p>
        {delta != null && (
          <span className={cn("inline-flex items-center gap-0.5 text-[11.5px] font-medium", delta >= 0 ? "text-primary" : "text-danger")}>
            {delta >= 0 ? <ArrowUpRight className="size-3" aria-hidden /> : <ArrowDownRight className="size-3" aria-hidden />}
            {Math.abs(delta)}%
          </span>
        )}
      </div>
      {note && <p className="mt-0.5 text-[11.5px] text-muted">{note}</p>}
    </div>
  );
}

export default function Overview() {
  const user = useAuth((s) => s.user);
  const admin = isAdmin(user);
  const { data: c } = useCounts();
  const { data: stats, isLoading: statsLoading } = useStats({ period: "30d" });
  const { data: trend, isLoading: trendLoading } = useTrends({ period: "30d", granularity: "day" });
  const { data: s } = useQuery<Status>({ queryKey: ["integ-status"], queryFn: () => api.get("/admin/integrations/status/").then((r) => r.data), enabled: admin });
  const { data: connectors } = useQuery<Connector[]>({ queryKey: ["connectors"], queryFn: () => api.get("/admin/connectors/").then((r) => r.data), enabled: admin, refetchInterval: 60_000 });

  const m = stats?.metrics;
  const pending = c ? c.reports + c.posts + c.flags + c.news + c.videos + c.intelligence + c.takedowns : 0;
  const col = c?.collected;
  const days = (trend ?? []).slice(-14);
  const last7 = days.slice(-7).reduce((n, t) => n + t.submissions, 0);
  const prev7 = days.slice(0, -7).reduce((n, t) => n + t.submissions, 0);
  const delta = days.length >= 14 && prev7 > 0 ? Math.round(((last7 - prev7) / prev7) * 100) : null;
  const cats = (stats?.by_category ?? []).slice(0, 5);
  const maxCat = Math.max(1, ...cats.map((x) => x.count));
  const health = (connectors ?? []).reduce<Record<string, number>>((acc, x) => ({ ...acc, [x.status]: (acc[x.status] ?? 0) + 1 }), {});
  const failing = (connectors ?? []).filter((x) => x.status === "error" || x.consecutive_failures > 0).slice(0, 4);
  const conn = s ? [
    ["AI provider", s.ai.configured, s.ai.configured ? `${s.ai.provider} · ${s.ai.model}` : "Set ANTHROPIC_API_KEY. Features fall back to rules."],
    ["YouTube Data API", s.youtube.configured, s.youtube.configured ? "Connected" : "Set YOUTUBE_API_KEY to discover videos"],
    ["Malware scanning", s.malware_scanning.configured, s.malware_scanning.configured ? "ClamAV connected" : "Set CLAMAV_HOST. Uploads stay private until approved."],
    ["Background jobs", !s.celery.eager, s.celery.eager ? "Running inline (development). Use Redis + Celery in production." : "Celery workers"],
    ["Email delivery", s.email.backend !== "console", s.email.backend === "console" ? "Printing to the server console. Configure SMTP for real delivery." : `Backend: ${s.email.backend}`],
  ] as const : [];

  return (
    <div className="space-y-8">
      <PageHeader eyebrow="Control room" title={`Hello, ${user?.public_name}`}
        description={admin ? "Everything across review, collection and publishing." : "What needs attention right now."} />

      {col && (
        <section className="space-y-3">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 className="font-semibold">Collected content</h2>
            <div className="flex items-center gap-3 text-[12.5px] font-medium">
              <Link to="/control/review" className="text-muted hover:text-primary">Review held items</Link>
              <Link to="/control/sources" className="text-muted hover:text-primary">Sources &amp; health</Link>
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Kpi label="Items collected" value={compact(col.total)} note="Every source, all time" />
            <Kpi label="Published alerts" value={compact(col.published)} tone="primary" note="Live on the public site" />
            <Kpi label="Held for review" value={compact(col.held)} tone="warning" note="Waiting in AI review" />
            <Kpi label="Last 24 hours" value={compact(col.today)} note={`${col.sources} sources with published items`} />
          </div>
        </section>
      )}

      {statsLoading && !m ? <Skeleton className="h-24" /> : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Kpi label="Submissions · 30 days" value={compact(m?.total_submissions)} delta={delta}
            note={delta == null ? undefined : `Last 7 days: ${compact(last7)}`} />
          <Kpi label="Verified incidents" value={compact(m?.verified_incidents)} tone="primary" note="Reviewed against evidence checks" />
          <Kpi label="Awaiting review" value={compact(m?.awaiting_review)} tone="warning" note="Reports not reviewed yet" />
          <Kpi label="Reported losses" value={taka(m?.reported_loss)} note="Self-reported and unconfirmed" />
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <section className="panel p-5">
          <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
            <div><h2 className="text-[15px] font-semibold">Submissions</h2><p className="text-[12px] text-muted">Last 30 days, from ScamGuard records</p></div>
            <Link to="/statistics" className="text-[12.5px] font-medium text-muted hover:text-primary">Full statistics</Link>
          </div>
          {trendLoading && !trend ? <Skeleton className="h-56" /> : trend?.length ? (
            <div className="h-56">
              <ResponsiveContainer>
                <AreaChart data={trend} margin={{ left: -18, right: 8, top: 8 }}>
                  <defs>
                    <linearGradient id="ovSub" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="var(--sg-secondary)" stopOpacity={0.35} /><stop offset="1" stopColor="var(--sg-secondary)" stopOpacity={0} /></linearGradient>
                  </defs>
                  <CartesianGrid stroke="var(--sg-border)" vertical={false} />
                  <XAxis dataKey="bucket" {...chartAxis} minTickGap={24} />
                  <YAxis {...chartAxis} allowDecimals={false} />
                  <Tooltip contentStyle={chartTooltip} cursor={{ stroke: "var(--sg-border)" }} />
                  <Area type="monotone" dataKey="submissions" name="Submissions" stroke="var(--sg-secondary)" fill="url(#ovSub)" strokeWidth={2} />
                  <Area type="monotone" dataKey="verified" name="Verified" stroke="var(--sg-primary)" fill="transparent" strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : <p className="py-16 text-center text-sm text-muted">No submissions in the last 30 days. Charts fill in as reports arrive.</p>}
        </section>

        <section className="panel p-5">
          <h2 className="text-[15px] font-semibold">Most reported categories</h2>
          <p className="text-[12px] text-muted">Last 30 days</p>
          {cats.length ? (
            <ul className="mt-4 space-y-2.5">
              {cats.map((x) => (
                <li key={x.category__slug} className="grid grid-cols-[1fr_36px] items-center gap-2 text-[13px]">
                  <div className="min-w-0">
                    <p className="flex items-center gap-1.5"><span className="size-1.5 shrink-0 rounded-full" style={{ background: x.category__color }} /><span className="truncate">{x.category__name}</span></p>
                    <span className="mt-1 block h-1.5 rounded-full bg-surface-2"><span className="block h-full rounded-full" style={{ width: `${(x.count / maxCat) * 100}%`, background: x.category__color }} /></span>
                  </div>
                  <span className="text-right font-mono">{x.count}</span>
                </li>
              ))}
            </ul>
          ) : <p className="py-12 text-center text-sm text-muted">No categorised reports yet.</p>}
        </section>
      </div>

      <section className="space-y-3">
        <div className="flex items-baseline justify-between gap-3">
          <h2 className="font-semibold">Review queues</h2>
          <Link to={pending ? "/control/moderation" : "/control/review"} className="text-[12.5px] font-medium text-muted hover:text-primary">
            {pending ? `${pending} waiting` : (col?.held ?? 0) ? `${col!.held} to review` : "All clear"}
          </Link>
        </div>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {QUEUES.map(([k, label]) => (
            <Link key={k} to={`/control/moderation?type=${k}`} className="panel p-4 hover:border-primary/40">
              <p className="text-[12.5px] text-muted">{label}</p>
              <p className={cn("mt-1 font-mono text-2xl", (c?.[k] ?? 0) > 0 ? "text-foreground" : "text-muted")}>{c?.[k] ?? "–"}</p>
            </Link>
          ))}
        </div>
      </section>

      {admin && (
        <div className="grid gap-4 lg:grid-cols-2 lg:items-start">
          <section className="panel space-y-3 p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="font-semibold">Collection health</h2>
              <Link to="/control/sources" className="text-[12.5px] font-medium text-muted hover:text-primary">Sources &amp; health</Link>
            </div>
            {!connectors ? <Skeleton className="h-24" /> : connectors.length ? (
              <>
                <div className="flex flex-wrap gap-1.5">
                  <Badge tone={health.error ? "danger" : "neutral"}>{health.error ?? 0} errors</Badge>
                  <Badge tone="primary">{health.active ?? 0} active</Badge>
                  <Badge tone="warning">{health.pending_configuration ?? 0} pending configuration</Badge>
                  <Badge>{health.disabled ?? 0} disabled</Badge>
                </div>
                {failing.length ? (
                  <ul className="divide-y divide-border text-[13px]">
                    {failing.map((x) => (
                      <li key={x.id} className="flex items-center gap-2 py-2">
                        <span className="min-w-0 flex-1 truncate">{x.name}</span>
                        <span className="shrink-0 text-[11.5px] text-danger">{x.consecutive_failures > 0 ? `${x.consecutive_failures} failures` : "error"}</span>
                      </li>
                    ))}
                  </ul>
                ) : <p className="text-[13px] text-muted">No failing connectors. Health updates every minute.</p>}
              </>
            ) : <p className="text-[13px] text-muted">No connectors configured yet.</p>}
          </section>

          {s && (
            <section className="space-y-2">
              <h2 className="font-semibold">Connections</h2>
              <div className="panel divide-y divide-border">
                {conn.map(([name, ok, note]) => (
                  <div key={name} className="flex items-center gap-3 p-3.5 text-sm">
                    {ok ? <CheckCircle2 className="size-4 shrink-0 text-primary" /> : <CircleDashed className="size-4 shrink-0 text-warning" />}
                    <span className="w-40 shrink-0 font-medium">{name}</span><span className="min-w-0 text-muted">{note}</span>
                  </div>
                ))}
                {s.social.map((x) => (
                  <div key={x.name} className="flex items-center gap-3 p-3.5 text-sm"><CircleDashed className="size-4 shrink-0 text-muted" /><span className="w-40 shrink-0 font-medium">{x.platform}</span><span className="min-w-0 text-muted">{x.name}: not configured. Collection needs an approved Meta app and Page permissions.</span></div>
                ))}
              </div>
            </section>
          )}
        </div>
      )}
    </div>
  );
}
