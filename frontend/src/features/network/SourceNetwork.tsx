import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { cn } from "@/lib/utils";
import { KIND_STYLE, type PlatformNode, usePlatformNodes, webglAvailable } from "./data";

const NetworkScene = lazy(() => import("./NetworkScene"));

const LEGEND = [
  ["news", "Newspapers & TV"], ["video", "YouTube"], ["social", "Social & community"], ["threat_intel", "Threat feeds"], ["government", "Official"],
] as const;

export function Legend({ nodes, className }: { nodes: PlatformNode[]; className?: string }) {
  const count = (k: string) => nodes.filter((n) => KIND_STYLE[n.kind]?.group === KIND_STYLE[k].group).length;
  return (
    <ul className={cn("flex flex-wrap gap-x-5 gap-y-2 text-[12.5px]", className)}>
      {LEGEND.map(([k, l]) => (
        <li key={k} className="flex items-center gap-2"><span className="size-2.5 rounded-full" style={{ background: KIND_STYLE[k].color, boxShadow: `0 0 12px ${KIND_STYLE[k].color}` }} />
          {l}<span className="opacity-55">{count(k)}</span></li>
      ))}
      <li className="flex items-center gap-2 opacity-70"><span className="size-2.5 rounded-full border border-current" />Waiting for access</li>
      <li className="flex items-center gap-2 opacity-70"><span className="relative size-2.5"><span className="absolute inset-0 rounded-full bg-white/80" /></span>Glow + flow = data arriving</li>
    </ul>
  );
}

/** Static fallback when WebGL isn't available (old devices, some privacy modes). */
function Flat({ nodes }: { nodes: PlatformNode[] }) {
  return (
    <div className="grid h-full content-center gap-2 p-6 sm:grid-cols-2 lg:grid-cols-3">
      {nodes.slice(0, 18).map((n) => (
        <div key={n.key} className="flex items-center gap-2 text-[13px]">
          <span className="size-2 rounded-full" style={{ background: n.status === "active" ? KIND_STYLE[n.kind]?.color : "#8b86a3" }} />
          <span className="truncate">{n.name}</span>
        </div>
      ))}
    </div>
  );
}

export function SourceNetwork({ className, interactive = true }: { className?: string; interactive?: boolean }) {
  const { nodes, isLoading } = usePlatformNodes();
  const box = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(false);
  const [gl] = useState(() => webglAvailable());
  const calm = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => setVisible(e.isIntersecting), { rootMargin: "200px" });
    io.observe(el);
    return () => io.disconnect();
  }, []);
  return (
    <div ref={box} className={cn("relative", className)}>
      {isLoading || !nodes.length ? (
        <div className="grid h-full place-items-center"><span className="size-16 animate-pulse rounded-full bg-[radial-gradient(circle,#7c4dff,transparent_70%)]" /></div>
      ) : !gl ? <Flat nodes={nodes} /> : visible ? (
        <Suspense fallback={<div className="grid h-full place-items-center"><span className="size-16 animate-pulse rounded-full bg-[radial-gradient(circle,#7c4dff,transparent_70%)]" /></div>}>
          <NetworkScene nodes={nodes} calm={!!calm} interactive={interactive} />
        </Suspense>
      ) : null}
    </div>
  );
}
