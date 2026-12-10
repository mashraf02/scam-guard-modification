import {
  Bell, BookOpen, Bot, ChartNoAxesColumn, ChevronDown, FileWarning, Flag, LayoutDashboard, LifeBuoy, LogOut, Menu as MenuIcon,
  MessagesSquare, Newspaper, Radar, ScanSearch, Search, ShieldCheck, Tv, User as UserIcon, Users,
  Briefcase, Fish, Globe, GraduationCap, Link2, Orbit, Send, Siren, TrendingUp, Wallet,
} from "lucide-react";
import { useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTrigger, Menu, MenuContent, MenuItem, MenuLabel, MenuSeparator, MenuTrigger } from "@/components/ui/overlay";
import { PixelShield } from "@/features/feed/Pixels";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import { useSiteConfig, useUnread } from "@/services/queries";
import { isModerator, useAuth } from "@/store/auth";

export const NAV = [
  { label: "Alerts", items: [
    { to: "/alerts", label: "Latest scam alerts", desc: "Everything collected, newest first", icon: Siren },
    { to: "/scam-news", label: "Scam news", desc: "Newspapers and TV, filtered to fraud", icon: Newspaper },
    { to: "/social-feed", label: "Social media feed", desc: "Community warnings, labelled until reviewed", icon: MessagesSquare },
    { to: "/videos", label: "Scam videos", desc: "TV reports from YouTube, play on site", icon: Tv },
    { to: "/sources", label: "Live source network", desc: "News, TV, YouTube, Facebook and feeds in 3D", icon: Orbit },
  ]},
  { label: "Scam types", items: [
    { to: "/financial-fraud", label: "Financial fraud", desc: "bKash, Nagad, Rocket, OTP, loans", icon: Wallet },
    { to: "/job-scams", label: "Job scams", desc: "Fake circulars, freelancing, visa", icon: Briefcase },
    { to: "/investment-scams", label: "Investment scams", desc: "Ponzi, crypto, gambling", icon: TrendingUp },
    { to: "/phishing-alerts", label: "Phishing alerts", desc: "Fake logins and look-alike sites", icon: Fish },
    { to: "/scams", label: "All scam categories", desc: "How each scam works and how to spot it", icon: Radar },
  ]},
  { label: "Check & report", items: [
    { to: "/check-url", label: "Check a suspicious URL", desc: "Phishing feeds and warning signs", icon: Link2 },
    { to: "/suspicious-websites", label: "Suspicious websites", desc: "BD-targeted phishing and malware links", icon: Globe },
    { to: "/analyzer", label: "Message analyzer", desc: "Check an SMS or message for warning signs", icon: ScanSearch },
    { to: "/submit-link", label: "Submit a scam link", desc: "Facebook, TikTok, YouTube or website link", icon: Send },
    { to: "/report", label: "Report a scam", desc: "Private by default, reviewed by moderators", icon: Flag },
    { to: "/track", label: "Track a report", desc: "Check status with your report code", icon: FileWarning },
  ]},
  { label: "Learn", items: [
    { to: "/literacy", label: "Scam literacy", desc: "How ScamGuard works, interactive guide and link check", icon: GraduationCap },
    { to: "/awareness", label: "Scam awareness", desc: "Guides, checklists and explainers", icon: BookOpen },
    { to: "/community", label: "Community", desc: "Warnings and stories from people", icon: Users },
    { to: "/statistics", label: "Statistics", desc: "Figures from collected records", icon: ChartNoAxesColumn },
    { to: "/cyberaid", label: "CyberAid assistant", desc: "Ask what to do next", icon: Bot },
    { to: "/about", label: "About & sources", desc: "What we monitor and how we publish", icon: ShieldCheck },
  ]},
];

export function Logo({ name = "ScamGuard" }: { name?: string }) {
  return (
    <Link to="/" className="flex items-center gap-2.5" aria-label={`${name} home`}>
      <PixelShield className="h-7 w-6" />
      <span className="font-display text-[19px] font-bold tracking-[-0.03em]">{name}</span>
    </Link>
  );
}

function AccountMenu() {
  const { user, clear } = useAuth();
  const nav = useNavigate();
  if (!user) return null;
  async function logout() {
    await api.post("/auth/logout/").catch(() => undefined);
    clear();
    nav("/");
  }
  return (
    <Menu>
      <MenuTrigger className="grid size-9 place-items-center rounded-full border border-border bg-surface-2 text-[13px] font-semibold hover:border-primary/50" aria-label="Account menu">
        {user.public_name[0]?.toUpperCase()}
      </MenuTrigger>
      <MenuContent>
        <MenuLabel>{user.public_name}</MenuLabel>
        <MenuItem onSelect={() => nav("/me")}><UserIcon /> Profile and reports</MenuItem>
        <MenuItem onSelect={() => nav("/notifications")}><Bell /> Notifications</MenuItem>
        {isModerator(user) && <MenuItem onSelect={() => nav("/control")}><LayoutDashboard /> Control room</MenuItem>}
        <MenuSeparator />
        <MenuItem onSelect={logout}><LogOut /> Sign out</MenuItem>
      </MenuContent>
    </Menu>
  );
}

function MobileNav() {
  const [open, setOpen] = useState(false);
  const user = useAuth((s) => s.user);
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant="ghost" size="icon" className="lg:hidden" aria-label="Open menu"><MenuIcon className="size-5" /></Button>
      </DialogTrigger>
      <DialogContent title="Menu" side="right" className="overflow-y-auto">
        <nav className="space-y-5" onClick={(e) => (e.target as HTMLElement).closest("a") && setOpen(false)}>
          {NAV.map((g) => (
            <div key={g.label}>
              <p className="eyebrow mb-1.5">{g.label}</p>
              {g.items.map((i) => (
                <Link key={i.to} to={i.to} className="flex items-center gap-3 rounded-sg px-2 py-2 text-sm hover:bg-surface-2">
                  <i.icon className="size-4 text-muted" />{i.label}
                </Link>
              ))}
            </div>
          ))}
          <div>
            <p className="eyebrow mb-1.5">Help</p>
            <Link to="/recovery" className="flex items-center gap-3 rounded-sg px-2 py-2 text-sm hover:bg-surface-2"><LifeBuoy className="size-4 text-muted" />Recovery center</Link>
            {isModerator(user) && <Link to="/control" className="flex items-center gap-3 rounded-sg px-2 py-2 text-sm hover:bg-surface-2"><LayoutDashboard className="size-4 text-muted" />Control room</Link>}
            {!user && <Link to="/login" className="flex items-center gap-3 rounded-sg px-2 py-2 text-sm hover:bg-surface-2"><Users className="size-4 text-muted" />Sign in</Link>}
          </div>
        </nav>
      </DialogContent>
    </Dialog>
  );
}

export function SiteHeader() {
  const { data: site } = useSiteConfig();
  const user = useAuth((s) => s.user);
  const { data: unread } = useUnread(!!user);
  const nav = useNavigate();
  return (
    <header className="sticky top-0 z-40 border-b border-border/70 bg-background/75 backdrop-blur-xl backdrop-saturate-150">
      <div className="mx-auto flex h-15 max-w-7xl items-center gap-6 px-4 py-3 sm:px-6">
        <Logo name={site?.site_name} />
        <nav className="hidden items-center gap-0.5 lg:flex" aria-label="Main">
          {NAV.map((g) => (
            <Menu key={g.label}>
              <MenuTrigger className="group inline-flex items-center gap-1 rounded-sg px-3 py-2 text-[13.5px] font-medium text-muted outline-none hover:text-foreground data-[state=open]:text-foreground">
                {g.label}<ChevronDown className="size-3.5 transition-transform group-data-[state=open]:rotate-180" />
              </MenuTrigger>
              <MenuContent align="start" className="w-80 p-1.5">
                {g.items.map((i) => (
                  <MenuItem key={i.to} onSelect={() => nav(i.to)} className="items-start py-2.5">
                    <i.icon className="mt-0.5" />
                    <span><span className="block font-medium">{i.label}</span><span className="block text-[12.5px] text-muted">{i.desc}</span></span>
                  </MenuItem>
                ))}
              </MenuContent>
            </Menu>
          ))}
          <NavLink to="/recovery" className={({ isActive }) => cn("whitespace-nowrap rounded-sg px-3 py-2 text-[13.5px] font-medium hover:text-foreground", isActive ? "text-foreground" : "text-muted")}>
            Recovery
          </NavLink>
          <NavLink to="/literacy" className={({ isActive }) => cn("whitespace-nowrap rounded-sg px-3 py-2 text-[13.5px] font-medium hover:text-foreground", isActive ? "text-foreground" : "text-muted")}>
            Scam Literacy
          </NavLink>
        </nav>
        <div className="ml-auto flex items-center gap-1.5">
          <Button variant="ghost" size="icon" onClick={() => nav("/search")} aria-label="Search"><Search className="size-[18px]" /></Button>
          {user && (
            <Button variant="ghost" size="icon" className="relative" onClick={() => nav("/notifications")} aria-label={`Notifications${unread?.count ? `, ${unread.count} unread` : ""}`}>
              <Bell className="size-[18px]" />
              {!!unread?.count && <span className="absolute right-1.5 top-1.5 size-2 rounded-full bg-primary" />}
            </Button>
          )}
          {isModerator(user) && <Button variant="secondary" size="sm" className="hidden sm:inline-flex" onClick={() => nav("/control")}><LayoutDashboard /> Control room</Button>}
          <Button size="sm" className="hidden sm:inline-flex" onClick={() => nav("/report")}><Flag /> Report a scam</Button>
          {user ? <AccountMenu /> : <Button variant="ghost" size="sm" onClick={() => nav("/login")}>Sign in</Button>}
          <MobileNav />
        </div>
      </div>
    </header>
  );
}
