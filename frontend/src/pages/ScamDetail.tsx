import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, BellPlus, BellRing, CheckCircle2, ExternalLink, Flag, ShieldCheck } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { toast } from "sonner";
import { AiLabel, DynamicIcon, EmptyState, ErrorState, SectionHeading } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/primitives";
import { ArticleCard, NewsCard, ReportCard } from "@/features/cards";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { useArticles, useCategory, useCategoryIntel, useNews, usePublicReports } from "@/services/queries";
import { useAuth } from "@/store/auth";

function SubscribeButton({ slug }: { slug: string }) {
  const user = useAuth((s) => s.user);
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["subs"], queryFn: () => api.get<string[]>("/notifications/subscriptions/").then((r) => r.data), enabled: !!user });
  const m = useMutation({
    mutationFn: () => api.post<string[]>("/notifications/subscriptions/", { category: slug }).then((r) => r.data),
    onSuccess: (d) => { qc.setQueryData(["subs"], d); toast.success(d.includes(slug) ? "You'll get alerts for new reviewed intelligence" : "Alerts turned off"); },
  });
  if (!user) return <Button variant="secondary" asChild><Link to="/login"><BellPlus /> Get alerts</Link></Button>;
  const on = data?.includes(slug);
  return <Button variant="secondary" onClick={() => m.mutate()} loading={m.isPending}>{on ? <BellRing /> : <BellPlus />}{on ? "Alerts on" : "Get alerts"}</Button>;
}

export default function ScamDetail() {
  const { slug } = useParams();
  const { data: c, isLoading, isError, refetch } = useCategory(slug);
  const { data: intel } = useCategoryIntel(slug);
  const { data: reports } = usePublicReports({ category: slug, page_size: 4 });
  const { data: news } = useNews({ category: slug, page_size: 2 });
  const { data: guides } = useArticles({ category: slug });

  if (isLoading) return <div className="mx-auto max-w-5xl space-y-4 px-4 py-12"><Skeleton className="h-10 w-80" /><Skeleton className="h-64" /></div>;
  if (isError || !c) return <div className="mx-auto max-w-5xl px-4 py-12"><ErrorState message="This category doesn't exist or was removed." onRetry={refetch} /></div>;

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6">
      <nav className="mb-6 text-[13px] text-muted" aria-label="Breadcrumb"><Link to="/scams" className="hover:text-foreground">Scam categories</Link> / {c.name}</nav>
      <header className="grid gap-6 border-b border-border pb-8 lg:grid-cols-[1fr_auto] lg:items-end">
        <div className="space-y-3">
          <span className="grid size-12 place-items-center rounded-sg-lg" style={{ background: `color-mix(in srgb, ${c.color} 16%, transparent)`, color: c.color }}>
            <DynamicIcon name={c.icon} className="size-6" />
          </span>
          <h1 className="text-3xl font-semibold md:text-[40px]">{c.name}</h1>
          <p className="max-w-2xl text-[16px] text-muted">{c.description || c.short}</p>
          <p className="font-mono text-[11.5px] text-muted">{c.report_count} published reports · {c.recent_count} in the last 30 days · Reviewed: ScamGuard editorial</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <SubscribeButton slug={c.slug} />
          <Button asChild><Link to={`/report?category=${c.slug}`}><Flag /> Report this scam</Link></Button>
        </div>
      </header>

      <div className="grid gap-10 py-10 lg:grid-cols-[1.6fr_1fr]">
        <div className="space-y-10">
          {c.tactics.length > 0 && (
            <section>
              <SectionHeading eyebrow="The pattern" title="How it usually works" />
              <ol className="relative space-y-4 border-l border-border pl-6">
                {c.tactics.map((t, i) => (
                  <li key={i} className="relative">
                    <span className="absolute -left-[33px] grid size-5 place-items-center rounded-full border border-border bg-surface font-mono text-[10.5px] text-primary">{i + 1}</span>
                    <p className="text-[15px]">{t}</p>
                  </li>
                ))}
              </ol>
            </section>
          )}
          {intel && intel.length > 0 && (
            <section>
              <SectionHeading eyebrow="Reviewed intelligence" title="What's being reported now" />
              <div className="space-y-3">
                {intel.map((i) => (
                  <Link key={i.id} to={`/intelligence/${i.id}`} className="panel block space-y-2 p-4 hover:border-primary/40">
                    <div className="flex items-center justify-between gap-2"><h3 className="font-semibold">{i.title}</h3><span className="text-[12px] text-muted">{formatDate(i.published_at)}</span></div>
                    <p className="text-sm text-muted">{i.summary}</p>
                    {i.ai_generated && <AiLabel model={i.ai_model} at={i.generated_at} />}
                  </Link>
                ))}
              </div>
            </section>
          )}
          <section>
            <SectionHeading eyebrow="Community" title="Related reports" to={`/statistics?category=${c.slug}`} linkLabel="Statistics" />
            {reports?.results.length ? <div className="grid gap-3 md:grid-cols-2">{reports.results.map((r) => <ReportCard key={r.id} r={r} />)}</div>
              : <EmptyState title="No published reports in this category yet" />}
          </section>
          {news && news.results.length > 0 && (
            <section><SectionHeading eyebrow="Sources" title="In the news" to="/news" /><div className="grid gap-3 md:grid-cols-2">{news.results.map((n) => <NewsCard key={n.id} n={n} />)}</div></section>
          )}
        </div>
        <aside className="space-y-4 lg:sticky lg:top-24 lg:self-start">
          {c.warning_signs.length > 0 && (
            <div className="panel p-5">
              <h2 className="mb-3 flex items-center gap-2 font-semibold"><AlertTriangle className="size-4 text-warning" /> Warning signs</h2>
              <ul className="space-y-2.5 text-sm">{c.warning_signs.map((w) => <li key={w} className="flex gap-2"><span className="mt-2 size-1.5 shrink-0 rounded-full bg-warning" />{w}</li>)}</ul>
            </div>
          )}
          {c.prevention.length > 0 && (
            <div className="panel p-5">
              <h2 className="mb-3 flex items-center gap-2 font-semibold"><ShieldCheck className="size-4 text-primary" /> How to protect yourself</h2>
              <ul className="space-y-2.5 text-sm">{c.prevention.map((w) => <li key={w} className="flex gap-2"><CheckCircle2 className="mt-0.5 size-4 shrink-0 text-primary" />{w}</li>)}</ul>
            </div>
          )}
          {guides?.results.map((a) => <ArticleCard key={a.slug} a={a} />)}
          <Link to="/recovery" className="panel-2 flex items-center justify-between p-4 text-sm hover:border-primary/40">Already affected? Open the recovery center <ExternalLink className="size-4 text-muted" /></Link>
        </aside>
      </div>
    </div>
  );
}
