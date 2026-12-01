import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { UrlRow } from "@/features/feed/FeedCard";
import FeedPage from "@/pages/feed/FeedPage";
import { useSuspiciousUrls } from "@/services/queries";

function Aside() {
  const { data } = useSuspiciousUrls({ page_size: 8 });
  return (
    <div className="panel p-5">
      <h2 className="font-semibold">Newest suspicious links</h2>
      <p className="mt-1 text-[13px] text-muted">From public phishing feeds, Bangladesh-related only.</p>
      {data?.results.length ? <ul className="mt-2 divide-y divide-border">{data.results.slice(0, 8).map((u) => <UrlRow key={u.id} u={u} />)}</ul>
        : <p className="mt-4 text-sm text-muted">None listed yet.</p>}
      <div className="mt-4 flex gap-2"><Button asChild size="sm"><Link to="/check-url">Check a link</Link></Button>
        <Button asChild size="sm" variant="secondary"><Link to="/suspicious-websites">See all</Link></Button></div>
    </div>
  );
}

export default function PhishingAlerts() {
  return (
    <FeedPage section="phishing" eyebrow="Phishing alerts" seed={17} aside={<Aside />}
      title={<>Fake logins, fake sites, <span className="ink-gradient">stolen OTPs.</span></>}
      description="Phishing campaigns, look-alike websites and OTP theft reported by news outlets, BGD e-GOV CIRT and security feeds." />
  );
}
