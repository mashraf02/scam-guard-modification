import { Search } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { EmptyState, ErrorState, PageHeader } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input, Segmented, Select, Skeleton } from "@/components/ui/primitives";
import { Composer } from "@/features/community/Composer";
import { PostCard } from "@/features/community/PostCard";
import { useCategories, usePosts } from "@/services/queries";
import { useAuth } from "@/store/auth";

function useDebounced<T>(v: T, ms = 350) {
  const [d, setD] = useState(v);
  useEffect(() => { const t = setTimeout(() => setD(v), ms); return () => clearTimeout(t); }, [v, ms]);
  return d;
}

export default function Community({ kind }: { kind: "post" | "story" }) {
  const user = useAuth((s) => s.user);
  const { data: cats } = useCategories();
  const [category, setCategory] = useState("");
  const [sort, setSort] = useState<"latest" | "helpful">("latest");
  const [q, setQ] = useState("");
  const search = useDebounced(q);
  const params = { kind, category: category || undefined, sort: sort === "helpful" ? "helpful" : undefined, search: search || undefined };
  const { data, isLoading, isError, refetch, fetchNextPage, hasNextPage, isFetchingNextPage } = usePosts(params);
  const posts = data?.pages.flatMap((p) => p.results) || [];
  const sentinel = useRef<HTMLDivElement>(null);
  const story = kind === "story";

  useEffect(() => {
    const el = sentinel.current;
    if (!el) return;
    const io = new IntersectionObserver((e) => e[0].isIntersecting && hasNextPage && !isFetchingNextPage && fetchNextPage(), { rootMargin: "400px" });
    io.observe(el);
    return () => io.disconnect();
  }, [hasNextPage, isFetchingNextPage, fetchNextPage]);

  return (
    <div className="mx-auto grid max-w-6xl gap-8 px-4 py-10 sm:px-6 lg:grid-cols-[1fr_300px]">
      <div className="min-w-0 space-y-5">
        <PageHeader eyebrow={story ? "Victim stories" : "Community feed"}
          title={story ? "In their own words" : "Warnings from the community"}
          description={story ? "First-hand accounts, reviewed by moderators before publishing. Some stories include distressing details." : "Short warnings, screenshots and links shared by people across Bangladesh. Every post is checked before it appears."} />
        {user ? <Composer kind={kind} /> : (
          <div className="panel flex flex-wrap items-center justify-between gap-3 p-4 text-sm">
            <span className="text-muted">Sign in to share a warning or story.</span>
            <Button asChild size="sm"><Link to={`/login?next=/${story ? "stories" : "community"}`}>Sign in</Link></Button>
          </div>
        )}
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative min-w-48 flex-1">
            <Search className="pointer-events-none absolute left-3 top-3 size-4 text-muted" />
            <Input className="pl-9" placeholder="Search posts" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search posts" />
          </div>
          <Select value={category} onChange={(e) => setCategory(e.target.value)} className="w-auto" aria-label="Category">
            <option value="">All categories</option>{cats?.map((c) => <option key={c.slug} value={c.slug}>{c.name}</option>)}
          </Select>
          <Segmented label="Sort" value={sort} onChange={setSort} options={[{ value: "latest", label: "Latest" }, { value: "helpful", label: "Most helpful" }]} />
        </div>
        {isError ? <ErrorState onRetry={refetch} /> : isLoading ? <div className="space-y-3"><Skeleton className="h-48" /><Skeleton className="h-48" /></div>
          : posts.length === 0 ? <EmptyState title={story ? "No stories here yet" : "No posts here yet"} body="Try another category, or be the first to warn others." />
          : <div className="space-y-4">{posts.map((p) => <PostCard key={p.id} post={p} />)}</div>}
        <div ref={sentinel} />
        {isFetchingNextPage && <Skeleton className="h-40" />}
        {hasNextPage && !isFetchingNextPage && <div className="text-center"><Button variant="secondary" onClick={() => fetchNextPage()}>Load more</Button></div>}
      </div>
      <aside className="space-y-4 lg:sticky lg:top-24 lg:self-start">
        <div className="panel space-y-3 p-5 text-sm">
          <h2 className="font-semibold">Before you post</h2>
          <ul className="space-y-2 text-muted">
            <li>Hide phone numbers, account numbers and faces in screenshots.</li>
            <li>Describe the method, not the person. Don't accuse anyone by name.</li>
            <li>Lost money? File a private <Link to="/report" className="text-primary">scam report</Link> too. It reaches moderators with your evidence kept private.</li>
          </ul>
          <Link to="/legal/guidelines" className="inline-block text-[13px] text-primary">Community guidelines</Link>
        </div>
        <div className="panel-2 space-y-2 p-5 text-sm">
          <p className="font-semibold">Labels you'll see</p>
          <p className="text-muted"><span className="text-secondary">Community reported</span>: a claim from a member, not independently checked.</p>
          <p className="text-muted"><span className="text-primary">Verified</span>: checked against ScamGuard's evidence process. Not a court finding.</p>
          <p className="text-muted"><span className="text-danger">Disputed</span>: someone challenged it and it's being reviewed.</p>
        </div>
      </aside>
    </div>
  );
}
