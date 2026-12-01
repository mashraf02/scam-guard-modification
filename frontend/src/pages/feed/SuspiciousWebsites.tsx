import { Globe, Search } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { EmptyState, ErrorState } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input, Segmented, Skeleton } from "@/components/ui/primitives";
import { UrlRow } from "@/features/feed/FeedCard";
import { FeedHero } from "@/pages/feed/FeedPage";
import { useSuspiciousUrls } from "@/services/queries";

export default function SuspiciousWebsites() {
  const [q, setQ] = useState("");
  const [term, setTerm] = useState("");
  const [type, setType] = useState("");
  const [page, setPage] = useState(1);
  const { data, isLoading, isError, refetch } = useSuspiciousUrls({ q: term || undefined, threat_type: type || undefined, page });
  return (
    <>
      <FeedHero eyebrow="Suspicious websites" seed={5} title={<>Look-alike sites that target <span className="ink-gradient">Bangladesh</span>.</>}
        description="Phishing and malware links reported by public threat-intelligence feeds (OpenPhish, URLhaus, PhishTank) that mention Bangladeshi brands, banks, wallets or .bd domains. Links are defanged so they can't be opened by accident.">
        <div className="flex flex-wrap gap-2">
          <form onSubmit={(e) => { e.preventDefault(); setTerm(q.trim()); setPage(1); }} className="flex gap-2">
            <div className="relative"><Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
              <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search a domain" className="h-11 w-72 pl-9" aria-label="Search a domain" /></div>
            <Button size="lg">Search</Button>
          </form>
          <Button asChild size="lg" variant="secondary"><Link to="/check-url">Check a link instead</Link></Button>
        </div>
      </FeedHero>
      <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
        <div className="mb-4 flex items-center justify-between gap-3">
          <Segmented label="Threat type" value={type} onChange={(v) => { setType(v); setPage(1); }}
            options={[{ value: "", label: "All" }, { value: "phishing", label: "Phishing" }, { value: "malware", label: "Malware" }]} />
          <span className="font-mono text-[12px] text-muted">{data ? `${data.count.toLocaleString()} listed` : ""}</span>
        </div>
        {isError ? <ErrorState onRetry={() => refetch()} /> : isLoading ? <Skeleton className="h-80" /> : !data?.results.length ? (
          <EmptyState icon={Globe} title="No Bangladesh-related links listed yet" body="The threat feeds are checked several times a day. Only links that mention Bangladeshi brands or .bd domains are kept." />
        ) : (
          <ul className="panel divide-y divide-border px-5">{data.results.map((u) => <UrlRow key={u.id} u={u} />)}</ul>
        )}
        {data && (data.next || data.previous) && (
          <div className="mt-6 flex justify-center gap-2">
            <Button variant="secondary" size="sm" disabled={!data.previous} onClick={() => setPage((p) => p - 1)}>Previous</Button>
            <Button variant="secondary" size="sm" disabled={!data.next} onClick={() => setPage((p) => p + 1)}>Next</Button>
          </div>
        )}
      </div>
    </>
  );
}
