/** Facebook's official Page Plugin: the visitor's browser loads the Page timeline directly from Facebook.
 *  No token, nothing collected by ScamGuard. Width is clamped to Facebook's 180–500px range. */
import { ExternalLink } from "lucide-react";
import { useEffect, useRef, useState } from "react";

export type Embed = { id: number; platform: string; name: string; url: string; description: string };

export function FacebookPage({ e, height = 560 }: { e: Embed; height?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(340);
  const [load, setLoad] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([x]) => setW(Math.max(180, Math.min(500, Math.floor(x.contentRect.width)))));
    ro.observe(el);
    const io = new IntersectionObserver(([x]) => x.isIntersecting && setLoad(true), { rootMargin: "300px" });
    io.observe(el);
    return () => { ro.disconnect(); io.disconnect(); };
  }, []);
  const src = `https://www.facebook.com/plugins/page.php?${new URLSearchParams({
    href: e.url, tabs: "timeline", width: String(w), height: String(height), small_header: "false",
    adapt_container_width: "true", hide_cover: "false", show_facepile: "false",
  })}`;
  return (
    <figure className="panel overflow-hidden">
      <figcaption className="flex items-start justify-between gap-3 border-b border-border p-4">
        <div className="min-w-0"><p className="font-semibold">{e.name}</p>{e.description && <p className="mt-0.5 text-[12.5px] text-muted">{e.description}</p>}</div>
        <a href={e.url} target="_blank" rel="noopener noreferrer" className="inline-flex shrink-0 items-center gap-1 text-[12.5px] font-medium text-primary">Open <ExternalLink className="size-3" /></a>
      </figcaption>
      <div ref={ref} className="relative flex justify-center bg-surface-2/40" style={{ minHeight: height }}>
        <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 p-6 text-center" aria-hidden>
          <span className="grid size-12 place-items-center rounded-full bg-[#1877f2] font-display text-[22px] font-bold text-white">f</span>
          <p className="text-[13px] font-medium">{e.name}</p>
          <p className="max-w-[220px] text-[12px] text-muted">Loading the page's latest posts from Facebook…</p>
          <div className="mt-2 w-full max-w-[260px] space-y-2">{[90, 70, 80].map((x) => <div key={x} className="h-2.5 animate-pulse rounded-full bg-border" style={{ width: `${x}%` }} />)}</div>
        </div>
        {load ? (
          <iframe title={`${e.name} on Facebook`} src={src} width={w} height={height} loading="lazy" className="relative border-0"
            allow="encrypted-media; clipboard-write; web-share" referrerPolicy="strict-origin-when-cross-origin" />
        ) : null}
      </div>
      <p className="border-t border-border px-4 py-2 text-[11.5px] text-muted">Shown by Facebook's Page Plugin. If it's blank, your browser may be blocking Facebook content: use “Open”.</p>
    </figure>
  );
}
