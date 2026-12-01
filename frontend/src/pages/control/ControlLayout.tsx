import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Brain, Inbox, Cog, ExternalLink, Gauge, LayoutTemplate, ListChecks, Palette, Radio, ScrollText, ShieldCheck, Sparkles } from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";
import { Logo } from "@/components/layout/SiteHeader";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import { isAdmin, useAuth } from "@/store/auth";

export type Counts = Record<"reports" | "posts" | "flags" | "news" | "videos" | "intelligence" | "takedowns", number>;
export const useCounts = () => useQuery({ queryKey: ["mod-counts"], queryFn: () => api.get<Counts>("/admin/moderation/counts/").then((r) => r.data), refetchInterval: 60_000 });

export default function ControlLayout() {
  const user = useAuth((s) => s.user);
  const { data: counts } = useCounts();
  const pending = counts ? counts.reports + counts.posts + counts.flags + counts.news + counts.videos + counts.intelligence : 0;
  const links = [
    { to: "/control", label: "Overview", icon: Gauge, end: true },
    { to: "/control/moderation", label: "Moderation", icon: ShieldCheck, badge: pending },
    { to: "/control/review", label: "AI review", icon: Sparkles },
    { to: "/control/submissions", label: "Submitted links", icon: Inbox },
    ...(isAdmin(user) ? [
      { to: "/control/sources", label: "Sources & health", icon: Radio },
      { to: "/control/logs", label: "Collection logs", icon: ListChecks },
      { to: "/control/intelligence", label: "Classifier & rules", icon: Brain },
      { to: "/control/theme", label: "Theme Studio", icon: Palette },
      { to: "/control/homepage", label: "Homepage builder", icon: LayoutTemplate },
      { to: "/control/automation", label: "Automation", icon: Cog },
      { to: "/control/audit", label: "Audit log", icon: ScrollText },
    ] : []),
  ];
  return (
    <div className="flex min-h-dvh">
      <aside className="sticky top-0 hidden h-dvh w-60 shrink-0 flex-col border-r border-border bg-surface/60 p-4 md:flex">
        <Logo />
        <p className="eyebrow mt-6 mb-2 px-2">Control room</p>
        <nav className="space-y-0.5">
          {links.map((l) => (
            <NavLink key={l.to} to={l.to} end={l.end}
              className={({ isActive }) => cn("flex items-center gap-2.5 rounded-sg px-2.5 py-2 text-sm", isActive ? "bg-surface-2 text-foreground" : "text-muted hover:text-foreground")}>
              <l.icon className="size-4" /><span className="flex-1">{l.label}</span>
              {!!l.badge && <span className="rounded-full bg-primary px-1.5 font-mono text-[11px] text-on-primary">{l.badge}</span>}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto space-y-1 text-sm">
          {isAdmin(user) && <a href="/django-admin/" target="_blank" rel="noreferrer" className="flex items-center gap-2 rounded-sg px-2.5 py-2 text-muted hover:text-foreground"><ExternalLink className="size-4" />Users and content admin</a>}
          <NavLink to="/" className="flex items-center gap-2 rounded-sg px-2.5 py-2 text-muted hover:text-foreground"><ArrowLeft className="size-4" />Back to site</NavLink>
        </div>
      </aside>
      <div className="min-w-0 flex-1">
        <nav className="flex gap-1 overflow-x-auto border-b border-border p-2 md:hidden">
          {links.map((l) => <NavLink key={l.to} to={l.to} end={l.end} className={({ isActive }) => cn("whitespace-nowrap rounded-sg px-3 py-1.5 text-sm", isActive ? "bg-surface-2" : "text-muted")}>{l.label}</NavLink>)}
        </nav>
        <main className="mx-auto max-w-7xl p-4 sm:p-8"><Outlet /></main>
      </div>
    </div>
  );
}
