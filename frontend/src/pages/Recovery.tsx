import { ArrowUpRight, ShieldOff } from "lucide-react";
import { Link } from "react-router-dom";
import { DynamicIcon, PageHeader } from "@/components/common";
import { Skeleton } from "@/components/ui/primitives";
import { useRecoveryGuides } from "@/services/queries";

export default function Recovery() {
  const { data, isLoading } = useRecoveryGuides();
  return (
    <div className="mx-auto max-w-5xl space-y-8 px-4 py-10 sm:px-6">
      <PageHeader eyebrow="Account recovery center" title="Lost access or money? Start here."
        description="Choose what happened. You'll get a short checklist and the provider's official recovery page. ScamGuard can't restore accounts itself." />
      <div className="flex gap-3 rounded-sg border border-warning/30 bg-warning/5 p-4 text-sm">
        <ShieldOff className="mt-0.5 size-5 shrink-0 text-warning" />
        <p><span className="font-medium">We will never ask for your password, OTP, PIN or recovery codes.</span> <span className="text-muted">Anyone who offers to "recover your ID" for a fee is usually running a second scam.</span></p>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        {isLoading && Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-28" />)}
        {data?.map((g) => (
          <Link key={g.slug} to={`/recovery/${g.slug}`} className="panel group flex gap-4 p-5 hover:border-primary/40">
            <span className="grid size-11 shrink-0 place-items-center rounded-sg bg-secondary/10 text-secondary"><DynamicIcon name={g.icon} className="size-5" /></span>
            <div className="min-w-0 flex-1"><h2 className="font-semibold group-hover:text-primary">{g.title}</h2><p className="mt-1 text-sm text-muted">{g.summary}</p></div>
            <ArrowUpRight className="size-4 shrink-0 text-muted" />
          </Link>
        ))}
      </div>
    </div>
  );
}
