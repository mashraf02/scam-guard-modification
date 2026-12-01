import { Radar, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { EmptyState, ErrorState } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input, Segmented, Select, Skeleton } from "@/components/ui/primitives";
import { FeedCard, VideoCard } from "@/features/feed/FeedCard";
import { PixelField } from "@/features/feed/Pixels";
import { useCategories, useFeed } from "@/services/queries";

export const GROUP_SLUGS: Record<string, string[]> = {
  financial: ["bkash-scam", "nagad-scam", "rocket-scam", "mfs-fraud", "otp-pin-fraud", "fake-loan", "online-shopping", "courier-scam", "lottery-prize"],
  jobs: ["job-recruitment", "freelancing-scam", "visa-immigration"],
  investment: ["investment", "cryptocurrency-scam", "ponzi-scheme", "online-gambling"],
  phishing: ["phishing", "fake-website", "otp-pin-fraud"],
  social: ["facebook-marketplace", "fake-facebook-page", "instagram-scam", "youtube-scam", "facebook-hacking", "impersonation", "romance", "fake-giveaway", "blackmail-extortion"],
};

export function FeedHero({ eyebrow, title, description, children, seed = 3 }: {
  eyebrow: string; title: React.ReactNode; description: string; children?: React.ReactNode; seed?: number;
}) {
  return (
    <section className="wash relative overflow-hidden border-b border-border">
      <PixelField className="absolute right-0 top-0 h-full w-[42%] opacity-80 max-md:hidden" seed={seed} cols={18} rows={10} />
      <div className="relative mx-auto max-w-7xl px-4 pb-10 pt-12 sm:px-6 md:pt-16">
        <p className="eyebrow mb-3">{eyebrow}</p>
        <h1 className="display-lg max-w-3xl">{title}</h1>
        <p className="mt-4 max-w-2xl text-[16px] text-muted">{description}</p>
        {children && <div className="mt-6">{children}</div>}
      </div>
    </section>
  );
}

type Props = {
  section: string; eyebrow: string; title: React.ReactNode; description: string; layout?: "grid" | "video";
  aside?: React.ReactNode; seed?: number;
};

export default function FeedPage({ section, eyebrow, title, description, layout = "grid", aside, seed }: Props) {
  const [sp, setSp] = useSearchParams();
  const [q, setQ] = useState(sp.get("q") ?? "");
  const { data: cats } = useCategories();
  const options = useMemo(() => {
    const allowed = GROUP_SLUGS[section];
    return (cats ?? []).filter((c) => !allowed || allowed.includes(c.slug));
  }, [cats, section]);
  const params = {
    section, category: sp.get("category") || undefined, language: sp.get("language") || undefined,
    label: sp.get("label") || undefined, q: sp.get("q") || undefined,
  };
  const feed = useFeed(params);
  const items = feed.data?.pages.flatMap((p) => p.results) ?? [];
  const total = feed.data?.pages[0]?.count ?? 0;
  const set = (k: string, v: string) => {
    const next = new URLSearchParams(sp);
    if (v) next.set(k, v); else next.delete(k);
    setSp(next, { replace: true });
  };

  return (
    <>
      <FeedHero eyebrow={eyebrow} title={title} description={description} seed={seed}>
        <form onSubmit={(e) => { e.preventDefault(); set("q", q.trim()); }} className="flex max-w-xl gap-2">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
            <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search titles, summaries, sources" className="h-11 pl-9" aria-label="Search this feed" />
          </div>
          <Button type="submit" size="lg">Search</Button>
        </form>
      </FeedHero>
      <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
        <div className="mb-6 flex flex-wrap items-center gap-3">
          <Select aria-label="Category" value={sp.get("category") ?? ""} onChange={(e) => set("category", e.target.value)} className="h-9 w-auto min-w-48">
            <option value="">All categories</option>
            {options.map((c) => <option key={c.slug} value={c.slug}>{c.name}</option>)}
          </Select>
          <Segmented label="Language" value={sp.get("language") ?? ""} onChange={(v) => set("language", v)}
            options={[{ value: "", label: "All" }, { value: "bn", label: "বাংলা" }, { value: "en", label: "English" }]} />
          <Segmented label="Trust" value={sp.get("label") ?? ""} onChange={(v) => set("label", v)}
            options={[{ value: "", label: "Everything" }, { value: "source", label: "From sources" }, { value: "ai_detected", label: "AI detected" }, { value: "verified", label: "Verified" }]} />
          <span className="ml-auto font-mono text-[12px] text-muted">{feed.isSuccess ? `${total.toLocaleString()} items` : ""}</span>
        </div>
        <div className={aside ? "grid gap-8 lg:grid-cols-[1fr_320px]" : ""}>
          <div>
            {feed.isError ? <ErrorState onRetry={() => feed.refetch()} /> : feed.isLoading ? (
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-48" />)}</div>
            ) : items.length === 0 ? (
              <EmptyState icon={Radar} title="Nothing published here yet"
                body="ScamGuard checks its sources on a schedule. Items appear once a source reports something that matches, so this list may be empty for a while." />
            ) : (
              <div className={layout === "video" ? "grid gap-x-5 gap-y-8 sm:grid-cols-2 xl:grid-cols-3" : aside ? "grid gap-4 md:grid-cols-2" : "grid gap-4 sm:grid-cols-2 xl:grid-cols-3"}>
                {items.map((it) => layout === "video" || it.video_id || it.embed_url ? <VideoCard key={it.id} item={it} /> : <FeedCard key={it.id} item={it} />)}
              </div>
            )}
            {feed.hasNextPage && (
              <div className="mt-8 text-center"><Button variant="secondary" loading={feed.isFetchingNextPage} onClick={() => feed.fetchNextPage()}>Load more</Button></div>
            )}
          </div>
          {aside && <aside className="space-y-4">{aside}</aside>}
        </div>
      </div>
    </>
  );
}
