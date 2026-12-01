import { ArrowLeft } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { ErrorState } from "@/components/common";
import { Skeleton } from "@/components/ui/primitives";
import { PostCard } from "@/features/community/PostCard";
import { usePost } from "@/services/queries";

export default function PostDetail() {
  const { id } = useParams();
  const { data, isLoading, isError } = usePost(id);
  return (
    <div className="mx-auto max-w-3xl space-y-4 px-4 py-10 sm:px-6">
      <Link to={data?.kind === "story" ? "/stories" : "/community"} className="inline-flex items-center gap-1.5 text-[13px] text-muted hover:text-foreground">
        <ArrowLeft className="size-4" /> Back to {data?.kind === "story" ? "stories" : "the feed"}
      </Link>
      {isLoading ? <Skeleton className="h-80" /> : isError || !data ? <ErrorState message="This post isn't available. It may be under review or removed." /> : <PostCard post={data} detail />}
    </div>
  );
}
