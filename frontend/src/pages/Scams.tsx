import { Search } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { DynamicIcon, ErrorState, PageHeader } from "@/components/common";
import { Input, Segmented, Skeleton } from "@/components/ui/primitives";
import { useCategories } from "@/services/queries";

export default function Scams() {
  const [sort, setSort] = useState<"trending" | "az">("trending");
  const [q, setQ] = useState("");
  const { data, isLoading, isError, refetch } = useCategories(sort === "trending");
  const list = useMemo(() => {
    const rows = (data || []).filter((c) => (c.name + c.short).toLowerCase().includes(q.toLowerCase()));
    return sort === "az" ? [...rows].sort((a, b) => a.name.localeCompare(b.name)) : rows;
  }, [data, q, sort]);

  return (
    <div className="mx-auto max-w-7xl space-y-8 px-4 py-10 sm:px-6">
      <PageHeader eyebrow="Scam category explorer" title="How scams in Bangladesh work"
        description="Each category explains the usual method, the warning signs and what to do. Counts come from moderated ScamGuard reports."
        actions={<Segmented label="Sort" value={sort} onChange={setSort} options={[{ value: "trending", label: "Most reported" }, { value: "az", label: "A–Z" }]} />} />
      <div className="relative max-w-md">
        <Search className="pointer-events-none absolute left-3 top-3 size-4 text-muted" />
        <Input className="pl-9" placeholder="Filter categories" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Filter categories" />
      </div>
      {isError ? <ErrorState onRetry={refetch} /> : (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {isLoading && Array.from({ length: 9 }).map((_, i) => <Skeleton key={i} className="h-44" />)}
          {list.map((c) => (
            <Link key={c.slug} to={`/scams/${c.slug}`} className="panel group flex gap-4 p-5 hover:border-primary/40">
              <span className="grid size-11 shrink-0 place-items-center rounded-sg" style={{ background: `color-mix(in srgb, ${c.color} 16%, transparent)`, color: c.color }}>
                <DynamicIcon name={c.icon} className="size-5" />
              </span>
              <div className="min-w-0 space-y-2">
                <h2 className="font-semibold leading-snug group-hover:text-primary">{c.name}</h2>
                <p className="text-sm text-muted">{c.short}</p>
                {c.warning_signs[0] && <p className="text-[12.5px] text-foreground/80"><span className="text-warning">Watch for:</span> {c.warning_signs[0]}</p>}
                <p className="font-mono text-[11px] text-muted">{c.report_count} published reports · {c.recent_count} in 30 days</p>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
