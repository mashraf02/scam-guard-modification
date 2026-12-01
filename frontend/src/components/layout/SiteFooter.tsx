import { Link } from "react-router-dom";
import { useSiteConfig } from "@/services/queries";
import { Logo, NAV } from "./SiteHeader";

const HELPLINES = [["Emergency", "999"], ["bKash", "16247"], ["Nagad", "16167"], ["Rocket", "16216"]];

export function SiteFooter() {
  const { data: site } = useSiteConfig();
  return (
    <footer className="mt-20 border-t border-border bg-surface/40">
      <div className="mx-auto grid max-w-7xl gap-10 px-4 py-12 sm:px-6 md:grid-cols-[1.4fr_repeat(4,1fr)]">
        <div className="space-y-4">
          <Logo name={site?.site_name} />
          <p className="max-w-xs text-sm text-muted">{site?.tagline}</p>
          <div className="grid max-w-xs grid-cols-2 gap-2">
            {HELPLINES.map(([n, num]) => (
              <a key={n} href={`tel:${num}`} className="panel-2 px-3 py-2 hover:border-primary/40">
                <span className="block text-[11px] text-muted">{n}</span>
                <span className="font-mono text-sm font-medium">{num}</span>
              </a>
            ))}
          </div>
        </div>
        {NAV.map((g) => (
          <div key={g.label}>
            <p className="eyebrow mb-3">{g.label}</p>
            <ul className="space-y-2 text-sm">
              {g.items.map((i) => <li key={i.to}><Link to={i.to} className="text-muted hover:text-foreground">{i.label}</Link></li>)}
            </ul>
          </div>
        ))}
      </div>
      <div className="border-t border-border">
        <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-5 text-[12.5px] text-muted sm:px-6 md:flex-row md:items-center md:justify-between">
          <p>{site?.footer_note}</p>
          <nav className="flex flex-wrap gap-x-4 gap-y-1" aria-label="Policies">
            <Link to="/legal/privacy" className="hover:text-foreground">Privacy</Link>
            <Link to="/legal/terms" className="hover:text-foreground">Terms</Link>
            <Link to="/legal/guidelines" className="hover:text-foreground">Community guidelines</Link>
            <Link to="/takedown" className="hover:text-foreground">Request removal</Link>
            {site?.contact_email && <a href={`mailto:${site.contact_email}`} className="hover:text-foreground">{site.contact_email}</a>}
          </nav>
        </div>
      </div>
    </footer>
  );
}
