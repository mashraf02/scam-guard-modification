import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import { api } from "@/lib/api";
import { timeAgo } from "@/lib/utils";

export type PublicSource = {
  id: number; platform: string; platform_key: string; kind: string; name: string; type: string; label: string; status: string;
  enabled: boolean; trust: string; interval_minutes: number; last_success_at: string | null; total_collected: number;
  total_published: number; website: string; note: string; latest: { id: string; title: string; published_at: string | null; video_id: string }[];
};

export type PlatformNode = {
  key: string; name: string; kind: string; status: string; statusText: string; collected: number; published: number;
  website: string; latest?: string; connectors: PublicSource[];
};

/** Colour, orbit ring and label for each kind of source. */
export const KIND_STYLE: Record<string, { color: string; orbit: 0 | 1 | 2; label: string; group: string }> = {
  government: { color: "#f6c453", orbit: 0, label: "Official", group: "official" },
  threat_intel: { color: "#ff5c8a", orbit: 0, label: "Threat intelligence", group: "threat" },
  news: { color: "#a78bfa", orbit: 1, label: "Newspaper", group: "news" },
  tv: { color: "#d8b4fe", orbit: 1, label: "TV news", group: "news" },
  search: { color: "#f0abfc", orbit: 1, label: "News search", group: "news" },
  video: { color: "#ff4e45", orbit: 2, label: "YouTube", group: "youtube" },
  social: { color: "#5b9dff", orbit: 2, label: "Social media", group: "social" },
  messaging: { color: "#34d399", orbit: 2, label: "Messaging", group: "social" },
  community: { color: "#fb923c", orbit: 2, label: "Community", group: "social" },
};

const RANK: Record<string, number> = { active: 0, scheduled: 1, error: 2, pending_configuration: 3, disabled: 4, unavailable: 5 };

export const usePublicSources = () =>
  useQuery({ queryKey: ["public-sources"], queryFn: () => api.get<PublicSource[]>("/sources/").then((r) => r.data), staleTime: 2 * 60_000 });

/** Collapse connectors into one node per platform (e.g. Prothom Alo = Google News + Website). */
export function usePlatformNodes() {
  const q = usePublicSources();
  const nodes = useMemo<PlatformNode[]>(() => {
    const m = new Map<string, PlatformNode>();
    for (const s of q.data ?? []) {
      // YouTube channels get their own dot, separate from the channel's website (e.g. "Somoy TV · YouTube").
      const yt = s.type.startsWith("youtube") && s.platform_key !== "youtube";
      const key = yt ? `${s.platform_key}:yt` : s.platform_key;
      const n = m.get(key) ?? { key, name: yt ? `${s.platform} · YouTube` : s.platform, kind: yt ? "video" : s.kind, status: "unavailable",
        statusText: "", collected: 0, published: 0, website: s.website, connectors: [] };
      n.connectors.push(s);
      n.collected += s.total_collected;
      n.published += s.total_published;
      // "Working" only after a successful run; enabled sources that haven't run yet are "scheduled".
      const st = !s.enabled ? (s.status === "unavailable" ? "unavailable" : "disabled")
        : s.status === "active" && !s.last_success_at ? "scheduled" : s.status;
      if ((RANK[st] ?? 9) < (RANK[n.status] ?? 9)) n.status = st;
      if (!n.latest && s.latest[0]) n.latest = s.latest[0].title;
      m.set(key, n);
    }
    for (const n of m.values()) {
      const last = n.connectors.map((c) => c.last_success_at).filter(Boolean).sort().pop();
      n.statusText = n.status === "active" ? `Working · checked ${timeAgo(last!)}` : n.status === "scheduled" ? "Scheduled · first check within the hour"
        : n.status === "pending_configuration" ? "Waiting for access (key or approval)"
        : n.status === "unavailable" ? "No supported API: not collected" : n.status === "error" ? "Having trouble: being retried" : "Paused";
    }
    return [...m.values()];
  }, [q.data]);
  return { ...q, nodes };
}

export function webglAvailable(): boolean {
  try {
    const c = document.createElement("canvas");
    return !!(c.getContext("webgl2") || c.getContext("webgl"));
  } catch {
    return false;
  }
}
