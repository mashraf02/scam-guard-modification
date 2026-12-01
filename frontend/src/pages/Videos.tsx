import { ExternalLink } from "lucide-react";
import { useEffect, useRef } from "react";
import { useSearchParams } from "react-router-dom";
import { AiLabel, CategoryChip, EmptyState, ErrorState, PageHeader } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/primitives";
import { VideoThumb } from "@/features/cards";
import { timeAgo } from "@/lib/utils";
import { useVideos } from "@/services/queries";
import type { Video } from "@/types/api";

function Player({ v }: { v: Video }) {
  const playable = v.available && v.embeddable;
  return (
    <section className="panel overflow-hidden">
      {playable ? (
        <div className="aspect-video bg-black">
          <iframe className="size-full" src={`https://www.youtube-nocookie.com/embed/${v.video_id}?autoplay=1&rel=0`} title={v.title}
            allow="autoplay; encrypted-media; picture-in-picture" allowFullScreen />
        </div>
      ) : (
        <div className="grid aspect-video place-items-center bg-surface-2 p-6 text-center">
          <div className="space-y-3">
            <p className="font-medium">{v.available ? "This video can't be embedded." : "This video is no longer available on YouTube."}</p>
            {v.available && <Button asChild variant="secondary"><a href={v.url} target="_blank" rel="noopener noreferrer">Watch on YouTube <ExternalLink /></a></Button>}
          </div>
        </div>
      )}
      <div className="space-y-2 p-5">
        <h2 className="text-lg font-semibold">{v.title}</h2>
        <p className="text-[13px] text-muted">{v.channel_title} · {timeAgo(v.published_at)} · <a href={v.url} target="_blank" rel="noopener noreferrer" className="hover:text-primary">Original on YouTube</a></p>
        {v.ai_summary && <div className="space-y-1.5 border-l-2 border-secondary/40 pl-3"><p className="text-sm">{v.ai_summary}</p><AiLabel model={v.ai_model} /></div>}
        <CategoryChip category={v.category} />
      </div>
    </section>
  );
}

export default function Videos() {
  const [sp, setSp] = useSearchParams();
  const { data, isLoading, isError, refetch } = useVideos({ page_size: 24 });
  const playingId = sp.get("v");
  const playing = data?.results.find((v) => v.video_id === playingId);
  const top = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (playingId) top.current?.scrollIntoView({ behavior: "smooth" });
  }, [playingId]);
  return (
    <div ref={top} className="mx-auto max-w-6xl space-y-8 px-4 py-10 sm:px-6">
      <PageHeader eyebrow="Video intelligence" title="Investigations and awareness videos"
        description="From YouTube channels approved by our team. Videos play in YouTube's own player with the channel credited. We never download or re-upload them." />
      {playing && <Player v={playing} />}
      {isError ? <ErrorState onRetry={refetch} /> : isLoading ? <div className="grid gap-5 sm:grid-cols-3"><Skeleton className="aspect-video" /><Skeleton className="aspect-video" /></div>
        : !data?.results.length ? <EmptyState title="No videos yet" body="An administrator needs to add YouTube channels and a YouTube API key before videos appear." />
        : <div className="grid gap-x-5 gap-y-7 sm:grid-cols-2 lg:grid-cols-3">{data.results.map((v) => <VideoThumb key={v.id} v={v} onPlay={() => setSp({ v: v.video_id })} />)}</div>}
    </div>
  );
}
