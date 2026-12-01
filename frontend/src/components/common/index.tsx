import {
  AlertTriangle, ArrowRight, AudioWaveform, Bitcoin, Briefcase, Dice5, Flag, Globe, Landmark, Laptop, Package, Plane, Play, Repeat, Store, Ticket, Bus, Camera, Copy, Fingerprint, Gift, HandCoins, HeartCrack, Inbox,
  KeyRound, LifeBuoy, Link2, Lock, type LucideIcon, Mail, Radar, RefreshCw, ShieldAlert, ShoppingBag, Signal, Siren,
  Smartphone, Sparkles, TrendingUp, UserX,
} from "lucide-react";
import ReactMarkdown from "react-markdown";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/primitives";
import { cn } from "@/lib/utils";
import type { CategoryMini, Status } from "@/types/api";

export function PageHeader({ eyebrow, title, description, actions, className }: {
  eyebrow?: string; title: React.ReactNode; description?: React.ReactNode; actions?: React.ReactNode; className?: string;
}) {
  return (
    <header className={cn("flex flex-col gap-4 border-b border-border pb-6 md:flex-row md:items-end md:justify-between", className)}>
      <div className="max-w-2xl space-y-2">
        {eyebrow && <p className="eyebrow">{eyebrow}</p>}
        <h1 className="text-[28px] font-semibold leading-tight md:text-[34px]">{title}</h1>
        {description && <p className="text-[15px] text-muted">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  );
}

export function SectionHeading({ eyebrow, title, to, linkLabel = "View all", description }: {
  eyebrow?: string; title: string; to?: string; linkLabel?: string; description?: string;
}) {
  return (
    <div className="mb-4 flex items-end justify-between gap-4">
      <div className="space-y-1">
        {eyebrow && <p className="eyebrow">{eyebrow}</p>}
        <h2 className="text-xl font-semibold">{title}</h2>
        {description && <p className="text-sm text-muted">{description}</p>}
      </div>
      {to && (
        <Link to={to} className="group inline-flex shrink-0 items-center gap-1 text-[13px] font-medium text-muted hover:text-primary">
          {linkLabel} <ArrowRight className="size-3.5 transition-transform group-hover:translate-x-0.5" />
        </Link>
      )}
    </div>
  );
}

export function EmptyState({ icon: Icon = Inbox, title, body, action, className }: {
  icon?: LucideIcon; title: string; body?: string; action?: React.ReactNode; className?: string;
}) {
  return (
    <div className={cn("flex flex-col items-center justify-center rounded-sg border border-dashed border-border px-6 py-12 text-center", className)}>
      <span className="mb-3 grid size-10 place-items-center rounded-full bg-surface-2 text-muted"><Icon className="size-5" /></span>
      <p className="font-medium">{title}</p>
      {body && <p className="mt-1 max-w-sm text-sm text-muted">{body}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message?: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-center gap-3 rounded-sg border border-danger/30 bg-danger/5 px-6 py-10 text-center">
      <AlertTriangle className="size-5 text-danger" />
      <p className="text-sm">{message || "We couldn't load this right now."}</p>
      {onRetry && <Button variant="secondary" size="sm" onClick={onRetry}><RefreshCw /> Try again</Button>}
    </div>
  );
}

export function PermissionDenied({ title = "You don't have access to this page" }: { title?: string }) {
  return <EmptyState icon={Lock} title={title} body="If you think this is wrong, contact a ScamGuard administrator." />;
}

const STATUS_TONE: Record<Status, "neutral" | "primary" | "secondary" | "danger" | "warning"> = {
  submitted: "neutral", under_review: "warning", community_reported: "secondary", verified: "primary",
  disputed: "danger", rejected: "danger", archived: "neutral",
};
const STATUS_LABEL: Record<Status, string> = {
  submitted: "Submitted", under_review: "Under review", community_reported: "Community reported", verified: "Verified",
  disputed: "Disputed", rejected: "Rejected", archived: "Archived",
};
export function StatusBadge({ status }: { status: Status }) {
  return (
    <Badge tone={STATUS_TONE[status]} title={status === "verified" ? "Reviewed against ScamGuard's evidence checks. Not a court finding." : status === "community_reported" ? "A community claim, not independently verified." : undefined}>
      <span className="size-1.5 rounded-full bg-current" aria-hidden />{STATUS_LABEL[status]}
    </Badge>
  );
}

/** Category icons are stored by name in the database; unknown names fall back to a shield. */
const ICONS: Record<string, LucideIcon> = {
  smartphone: Smartphone, "key-round": KeyRound, "user-x": UserX, copy: Copy, "link-2": Link2, "shopping-bag": ShoppingBag,
  briefcase: Briefcase, "trending-up": TrendingUp, "hand-coins": HandCoins, siren: Siren, bus: Bus, fingerprint: Fingerprint,
  signal: Signal, "audio-waveform": AudioWaveform, "heart-crack": HeartCrack, gift: Gift, radar: Radar, camera: Camera,
  mail: Mail, "life-buoy": LifeBuoy, "shield-alert": ShieldAlert, store: Store, flag: Flag, play: Play, laptop: Laptop,
  bitcoin: Bitcoin, ticket: Ticket, package: Package, plane: Plane, globe: Globe, landmark: Landmark, repeat: Repeat, "dice-5": Dice5,
};
export function DynamicIcon({ name, className }: { name: string; className?: string }) {
  const Icon = ICONS[name] || ShieldAlert;
  return <Icon className={className} aria-hidden />;
}

export function CategoryChip({ category, size = "sm" }: { category: CategoryMini | null | undefined; size?: "sm" | "md" }) {
  if (!category) return null;
  return (
    <Link to={`/scams/${category.slug}`}
      className={cn("inline-flex items-center gap-1.5 rounded-full border border-border bg-surface-2/60 font-medium text-foreground/90 hover:border-primary/40",
        size === "sm" ? "px-2 py-0.5 text-[11.5px]" : "px-3 py-1 text-[13px]")}>
      <span className="size-1.5 rounded-full" style={{ background: category.color }} />
      {category.name}
    </Link>
  );
}

export function Markdown({ children }: { children: string }) {
  return <div className="prose-sg"><ReactMarkdown>{children}</ReactMarkdown></div>;
}

export function AiLabel({ model, at }: { model?: string; at?: string | null }) {
  return (
    <span className="inline-flex items-center gap-1.5 font-mono text-[10.5px] uppercase tracking-wider text-muted" title={model ? `Model: ${model}` : undefined}>
      <Sparkles className="size-3 text-secondary" /> AI-generated{at ? ` · ${new Date(at).toLocaleDateString("en-GB")}` : ""}
    </span>
  );
}

export function Pill({ children, className }: { children: React.ReactNode; className?: string }) {
  return <span className={cn("rounded-full border border-border px-2 py-0.5 font-mono text-[10.5px] uppercase tracking-wider text-muted", className)}>{children}</span>;
}
