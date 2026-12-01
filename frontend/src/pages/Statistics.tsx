import { Info } from "lucide-react";
import { useMemo } from "react";
import { useSearchParams } from "react-router-dom";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { EmptyState, ErrorState, PageHeader } from "@/components/common";
import { Input, Segmented, Select, Skeleton } from "@/components/ui/primitives";
import { CHANNELS, compact, DIVISIONS, PERIODS, taka } from "@/lib/utils";
import { useCategories, useSiteConfig, useStats, useTrends } from "@/services/queries";

const STATUSES = [["", "All statuses"], ["submitted", "Submitted"], ["under_review", "Under review"], ["community_reported", "Community reported"], ["verified", "Verified"], ["disputed", "Disputed"], ["rejected", "Rejected"], ["archived", "Archived"]];
const GRAN = [{ value: "day", label: "Daily" }, { value: "week", label: "Weekly" }, { value: "month", label: "Monthly" }, { value: "quarter", label: "Quarterly" }, { value: "year", label: "Yearly" }] as const;
type Gran = (typeof GRAN)[number]["value"];

const tooltipStyle = { background: "var(--sg-surface)", border: "1px solid var(--sg-border)", borderRadius: "var(--sg-radius)", color: "var(--sg-text)", fontSize: 12 };
const axis = { stroke: "var(--sg-text-muted)", fontSize: 11, tickLine: false, axisLine: false } as const;

function Metric({ label, value, def, tone }: { label: string; value: string; def?: string; tone?: string }) {
  return (
    <div className="bg-surface p-4">
      <p className="flex items-center gap-1.5 text-[12.5px] text-muted">{label}
        {def && <span title={def} className="cursor-help"><Info className="size-3.5" aria-label={def} /></span>}
      </p>
      <p className="mt-1 font-mono text-[26px] font-medium tracking-tight" style={tone ? { color: tone } : undefined}>{value}</p>
    </div>
  );
}

function ChartCard({ title, children, note }: { title: string; children: React.ReactNode; note?: string }) {
  return (
    <section className="panel p-5">
      <h2 className="mb-4 text-[15px] font-semibold">{title}</h2>
      {children}
      {note && <p className="mt-3 text-[12px] text-muted">{note}</p>}
    </section>
  );
}

export default function Statistics() {
  const [sp, setSp] = useSearchParams();
  const params = useMemo(() => Object.fromEntries([...sp.entries()].filter(([, v]) => v)), [sp]);
  const filters = { period: "30d", ...params };
  const gran = (sp.get("granularity") as Gran) || "day";
  const set = (k: string, v: string) => { const n = new URLSearchParams(sp); v ? n.set(k, v) : n.delete(k); if (k === "division") n.delete("district"); setSp(n, { replace: true }); };
  const { data: cats } = useCategories();
  const { data: site } = useSiteConfig();
  const { data, isLoading, isError, refetch } = useStats(filters);
  const { data: trend } = useTrends({ ...filters, granularity: gran });
  const m = data?.metrics;
  const d = data?.definitions || {};
  const empty = m && m.total_submissions === 0;

  return (
    <div className="mx-auto max-w-7xl space-y-8 px-4 py-10 sm:px-6">
      <PageHeader eyebrow="Scam statistics" title="What people are reporting"
        description={site?.stats_disclosure || "Every number on this page is calculated from ScamGuard records."} />

      <div className="panel flex flex-wrap items-center gap-2 p-3">
        <Segmented label="Time period" value={filters.period} onChange={(v) => set("period", v)} options={[...PERIODS, { value: "custom", label: "Custom" }]} />
        {filters.period === "custom" && (
          <div className="flex items-center gap-2">
            <Input type="date" value={sp.get("from") || ""} onChange={(e) => set("from", e.target.value)} className="h-9 w-auto" aria-label="From date" />
            <span className="text-muted">to</span>
            <Input type="date" value={sp.get("to") || ""} onChange={(e) => set("to", e.target.value)} className="h-9 w-auto" aria-label="To date" />
          </div>
        )}
        <Select value={sp.get("category") || ""} onChange={(e) => set("category", e.target.value)} className="h-9 w-auto" aria-label="Category">
          <option value="">All categories</option>{cats?.map((c) => <option key={c.slug} value={c.slug}>{c.name}</option>)}
        </Select>
        <Select value={sp.get("division") || ""} onChange={(e) => set("division", e.target.value)} className="h-9 w-auto" aria-label="Division">
          <option value="">All divisions</option>{DIVISIONS.map((x) => <option key={x}>{x}</option>)}
        </Select>
        <Select value={sp.get("status") || ""} onChange={(e) => set("status", e.target.value)} className="h-9 w-auto" aria-label="Status">
          {STATUSES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </Select>
        <Select value={sp.get("channel") || ""} onChange={(e) => set("channel", e.target.value)} className="h-9 w-auto" aria-label="Channel">
          <option value="">All channels</option>{Object.entries(CHANNELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </Select>
      </div>

      {isError ? <ErrorState onRetry={refetch} /> : isLoading || !m ? <Skeleton className="h-96" /> : (
        <>
          <div className="grid overflow-hidden rounded-sg border border-border sm:grid-cols-2 lg:grid-cols-4 [&>*]:border-border sm:[&>*:nth-child(n+3)]:border-t lg:[&>*:nth-child(n+3)]:border-t-0 lg:[&>*:nth-child(n+5)]:border-t [&>*:not(:first-child)]:border-l">
            <Metric label="Community submissions" value={compact(m.total_submissions)} def={d.total_submissions} />
            <Metric label="Distinct incidents" value={compact(m.distinct_incidents)} def={d.distinct_incidents} />
            <Metric label="Verified incidents" value={compact(m.verified_incidents)} def={d.verified_incidents} tone="var(--sg-primary)" />
            <Metric label="Awaiting review" value={compact(m.awaiting_review)} def={d.awaiting_review} tone="var(--sg-warning)" />
            <Metric label="Linked duplicates" value={compact(m.duplicate_linked)} def={d.duplicate_linked} />
            <Metric label="Reported losses (self-reported)" value={taka(m.reported_loss)} def={d.reported_loss} />
            <Metric label="Confirmed losses" value={taka(m.confirmed_loss)} def={d.confirmed_loss} />
            <Metric label="Smallest group shown" value={`${data.min_group_size}+`} def="Locations with fewer reports are grouped so individuals can't be identified." />
          </div>

          {empty ? <EmptyState title="No reports match these filters" body="Try a longer time period or remove a filter. ScamGuard never fills gaps with estimated numbers." /> : (
            <>
              <ChartCard title="Submissions over time">
                <div className="mb-3"><Segmented label="Granularity" value={gran} onChange={(v) => set("granularity", v)} options={[...GRAN]} /></div>
                <div className="h-64">
                  <ResponsiveContainer>
                    <AreaChart data={trend || []} margin={{ left: -18, right: 8, top: 8 }}>
                      <defs>
                        <linearGradient id="gSub" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="var(--sg-secondary)" stopOpacity={0.35} /><stop offset="1" stopColor="var(--sg-secondary)" stopOpacity={0} /></linearGradient>
                      </defs>
                      <CartesianGrid stroke="var(--sg-border)" vertical={false} />
                      <XAxis dataKey="bucket" {...axis} minTickGap={24} />
                      <YAxis {...axis} allowDecimals={false} />
                      <Tooltip contentStyle={tooltipStyle} cursor={{ stroke: "var(--sg-border)" }} />
                      <Area type="monotone" dataKey="submissions" name="Submissions" stroke="var(--sg-secondary)" fill="url(#gSub)" strokeWidth={2} />
                      <Area type="monotone" dataKey="verified" name="Verified" stroke="var(--sg-primary)" fill="transparent" strokeWidth={2} />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>

              <div className="grid gap-4 lg:grid-cols-2">
                <ChartCard title="Most reported categories">
                  <div style={{ height: Math.max(160, data.by_category.length * 34) }}>
                    <ResponsiveContainer>
                      <BarChart data={data.by_category} layout="vertical" margin={{ left: 0, right: 16 }}>
                        <XAxis type="number" hide allowDecimals={false} />
                        <YAxis type="category" dataKey="category__name" width={170} {...axis} />
                        <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "var(--sg-surface-2)" }} />
                        <Bar dataKey="count" name="Reports" radius={[0, 4, 4, 0]} barSize={14}>
                          {data.by_category.map((c) => <Cell key={c.category__slug} fill={c.category__color} />)}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </ChartCard>
                <ChartCard title="Channel scammers used">
                  <div style={{ height: Math.max(160, data.by_channel.length * 34) }}>
                    <ResponsiveContainer>
                      <BarChart data={data.by_channel} layout="vertical" margin={{ left: 0, right: 16 }}>
                        <XAxis type="number" hide allowDecimals={false} />
                        <YAxis type="category" dataKey="label" width={170} {...axis} />
                        <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "var(--sg-surface-2)" }} />
                        <Bar dataKey="count" name="Reports" fill="var(--sg-secondary)" radius={[0, 4, 4, 0]} barSize={14} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </ChartCard>
              </div>

              <div className="grid gap-4 lg:grid-cols-3">
                <ChartCard title={sp.get("division") ? `Districts in ${sp.get("division")}` : "Divisions"} note={`Areas with fewer than ${data.min_group_size} reports are grouped together.`}>
                  <ul className="space-y-2">
                    {(sp.get("division") ? data.by_district.map((x) => ({ name: x.district, count: x.count })) : data.by_division.map((x) => ({ name: x.division, count: x.count }))).map((r) => {
                      const max = Math.max(...data.by_division.map((x) => x.count), ...data.by_district.map((x) => x.count), 1);
                      return (
                        <li key={r.name} className="grid grid-cols-[110px_1fr_36px] items-center gap-2 text-[13px]">
                          <span className="truncate text-muted">{r.name}</span>
                          <span className="h-1.5 rounded-full bg-surface-2"><span className="block h-full rounded-full bg-secondary" style={{ width: `${(r.count / max) * 100}%` }} /></span>
                          <span className="text-right font-mono">{r.count}</span>
                        </li>
                      );
                    })}
                  </ul>
                </ChartCard>
                <ChartCard title="Review status">
                  <ul className="space-y-2 text-[13px]">{data.by_status.map((s) => <li key={s.status} className="flex justify-between"><span className="text-muted">{s.label}</span><span className="font-mono">{s.count}</span></li>)}</ul>
                </ChartCard>
                <ChartCard title="Sources" note="News and videos count only reviewed, scam-related items.">
                  <ul className="space-y-2 text-[13px]">{data.by_source.map((s) => <li key={s.source} className="flex justify-between"><span className="text-muted">{s.label}</span><span className="font-mono">{s.count}</span></li>)}</ul>
                </ChartCard>
              </div>
            </>
          )}
          <p className="text-[12px] text-muted">Generated {new Date(data.generated_at).toLocaleString("en-GB")}. Verified means reviewed against ScamGuard's documented checks. It is not a court finding.</p>
        </>
      )}
    </div>
  );
}
