import { Bot } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { EmptyState, PageHeader } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Segmented, Skeleton } from "@/components/ui/primitives";
import { ArticleCard } from "@/features/cards";
import { useArticles } from "@/services/queries";

const KINDS = [{ value: "", label: "All" }, { value: "guide", label: "Guides" }, { value: "checklist", label: "Checklists" }, { value: "explainer", label: "Explainers" }, { value: "faq", label: "FAQ" }];

export default function Awareness() {
  const [kind, setKind] = useState("");
  const { data, isLoading } = useArticles({ kind: kind || undefined, page_size: 50 });
  return (
    <div className="mx-auto max-w-6xl space-y-8 px-4 py-10 sm:px-6">
      <PageHeader eyebrow="Awareness library" title="Learn the tricks before they reach you"
        description="Practical guides and checklists written for everyday situations in Bangladesh."
        actions={<Button asChild variant="secondary"><Link to="/cyberaid"><Bot /> Ask CyberAid</Link></Button>} />
      <Segmented label="Type" value={kind} onChange={setKind} options={KINDS} />
      {isLoading ? <div className="grid gap-3 md:grid-cols-3"><Skeleton className="h-36" /><Skeleton className="h-36" /><Skeleton className="h-36" /></div>
        : !data?.results.length ? <EmptyState title="Nothing here yet" />
        : <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">{data.results.map((a) => <ArticleCard key={a.slug} a={a} />)}</div>}
    </div>
  );
}
