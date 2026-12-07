import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Brain, Inbox, Cog, ExternalLink, Gauge, LayoutTemplate, ListChecks, LogOut, Menu, Palette, Radio, ScrollText, ShieldCheck, Sparkles, type LucideIcon } from "lucide-react";
import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { Logo } from "@/components/layout/SiteHeader";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/overlay";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import { isAdmin, useAuth } from "@/store/auth";

export type Counts = Record<"reports" | "posts" | "flags" | "news" | "videos" | "intelligence" | "takedowns", number> & {
  collected?: { total: number; published: number; held: number; today: number; sources: number };
};
export const useCounts = () => useQuery({ queryKey: ["mod-counts"], queryFn: () => api.get<Counts>("/admin/moderation/counts/").then((r) => r.data), refetchInterval: 60_000 });

/** Django's own admin lives outside the SPA; in dev Vite only proxies /api and /media. */
const DJANGO_ADMIN = import.meta.env.VITE_DJANGO_ADMIN_URL || (import.meta.env.DEV ? "http://127.0.0.1:8000/django-admin/" : "/django-admin/");

type Link = { to: string; label: string; icon: LucideIcon; end?: boolean; badge?: number };

export default function ControlLayout() {
  const user = useAuth((s) => s.user);
  const clear = useAuth((s) => s.clear);
  const { data: counts } = useCounts();
  const [menu, setMenu] = useState(false);

  async function logout() {
    await api.post("/auth/logout/").catch(() => undefined);
    clear();
    // Full load, so the protected route can't bounce us to /login on the way out.
    window.location.replace("/");
  }
  const admin = isAdmin(user);
  const pending = counts ? counts.reports + counts.posts + counts.flags + counts.news + counts.videos + counts.intelligence + counts.takedowns : 0;
  const groups: { label: string; admin?: boolean; links: Link[] }[] = [
    { label: "Review", links: [
      { to: "/control", label: "Overview", icon: Gauge, end: true },
      { to: "/control/moderation", label: "Moderation", icon: ShieldCheck, badge: pending },
      { to: "/control/review", label: "AI review", icon: Sparkles },
      { to: "/control/submissions", label: "Submitted links", icon: Inbox },
    ] },
    ...(admin ? [
      { label: "Collection", links: [
        { to: "/control/sources", label: "Sources & health", icon: Radio },
        { to: "/control/logs", label: "Collection logs", icon: ListChecks },
        { to: "/control/automation", label: "Automation", icon: Cog },
      ] },
      { label: "Configuration", links: [
        { to: "/control/intelligence", label: "Classifier & rules", icon: Brain },
        { to: "/control/theme", label: "Theme Studio", icon: Palette },
        { to: "/control/homepage", label: "Homepage builder", icon: LayoutTemplate },
        { to: "/control/audit", label: "Audit log", icon: ScrollText },
      ] },
    ] : []),
  ];

  const item = (l: Link, onNavigate?: () => void) => (
    <NavLink key={l.to} to={l.to} end={l.end} onClick={onNavigate}
      className={({ isActive }) => cn("flex items-center gap-2.5 rounded-sg px-2.5 py-2 text-sm", isActive ? "bg-surface-2 text-foreground" : "text-muted hover:text-foreground")}>
      <l.icon className="size-4" /><span className="flex-1">{l.label}</span>
      {!!l.badge && <span className="rounded-full bg-primary px-1.5 font-mono text-[11px] text-on-primary">{l.badge}</span>}
    </NavLink>
  );

  return (
    <div className="flex min-h-dvh">
      <aside className="sticky top-0 hidden h-dvh w-60 shrink-0 flex-col overflow-y-auto border-r border-border bg-surface/60 p-4 md:flex">
        <Logo />
        {groups.map((g, i) => (
          <div key={g.label}>
            <p className={cn("eyebrow mb-2 px-2", i === 0 ? "mt-6" : "mt-5")}>{g.label}</p>
            <nav className="space-y-0.5">{g.links.map((l) => item(l))}</nav>
          </div>
        ))}
        <div className="mt-auto space-y-1 border-t border-border pt-3 text-sm">
          <p className="truncate px-2.5 pb-1 text-[11.5px] text-muted">Signed in as <span className="text-foreground">{user?.public_name}</span></p>
          {admin && <a href={DJANGO_ADMIN} target="_blank" rel="noreferrer" className="flex items-center gap-2 rounded-sg px-2.5 py-2 text-muted hover:text-foreground"><ExternalLink className="size-4" />Users and content admin</a>}
          <NavLink to="/" className="flex items-center gap-2 rounded-sg px-2.5 py-2 text-muted hover:text-foreground"><ArrowLeft className="size-4" />Back to site</NavLink>
          <button type="button" onClick={logout} className="flex w-full items-center gap-2 rounded-sg px-2.5 py-2 text-left text-muted hover:text-foreground"><LogOut className="size-4" />Sign out</button>
        </div>
      </aside>
      <div className="min-w-0 flex-1">
        <div className="sticky top-0 z-30 flex items-center justify-between gap-3 border-b border-border bg-background/90 p-3 backdrop-blur md:hidden">
          <Logo />
          <Button variant="secondary" size="sm" onClick={() => setMenu(true)} aria-haspopup="dialog"><Menu />Menu</Button>
        </div>
        <main className="mx-auto max-w-7xl p-4 sm:p-8"><Outlet /></main>
      </div>
      <Dialog open={menu} onOpenChange={setMenu}>
        <DialogContent title="Control room" description={admin ? "Review, collection and configuration." : "Review queues and submitted links."}>
          <div className="space-y-4">
            {groups.map((g) => (
              <div key={g.label}>
                <p className="eyebrow mb-2 px-1">{g.label}</p>
                <nav className="space-y-0.5">{g.links.map((l) => item(l, () => setMenu(false)))}</nav>
              </div>
            ))}
            <div className="space-y-1 border-t border-border pt-3">
              <p className="truncate px-1 pb-1 text-[11.5px] text-muted">Signed in as <span className="text-foreground">{user?.public_name}</span></p>
              {admin && <a href={DJANGO_ADMIN} target="_blank" rel="noreferrer" className="flex items-center gap-2 rounded-sg px-2.5 py-2 text-sm text-muted hover:text-foreground"><ExternalLink className="size-4" />Users and content admin</a>}
              <NavLink to="/" onClick={() => setMenu(false)} className="flex items-center gap-2 rounded-sg px-2.5 py-2 text-sm text-muted hover:text-foreground"><ArrowLeft className="size-4" />Back to site</NavLink>
              <button type="button" onClick={() => { setMenu(false); logout(); }} className="flex w-full items-center gap-2 rounded-sg px-2.5 py-2 text-left text-sm text-muted hover:text-foreground"><LogOut className="size-4" />Sign out</button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
