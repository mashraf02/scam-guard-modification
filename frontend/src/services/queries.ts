import { keepPreviousData, useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, relativeNext } from "@/lib/api";
import { useAuth } from "@/store/auth";
import type {
  FeedHome, FeedItem, FeedStats, SuspiciousUrl,
  Article, Category, Comment, Intelligence, News, Notification, Paginated, Post, PrivateReport, PublicReport,
  RecoveryGuide, SiteConfig, Stats, Video,
} from "@/types/api";

const get = <T,>(url: string, params?: Record<string, unknown>) => api.get<T>(url, { params }).then((r) => r.data);

export const useSiteConfig = (preview = false) =>
  useQuery({ queryKey: ["site-config", preview], queryFn: () => get<SiteConfig>("/site-config/", preview ? { preview: 1 } : undefined), staleTime: 5 * 60_000 });

export const useCategories = (trending = false) =>
  useQuery({ queryKey: ["categories", trending], queryFn: () => get<Category[]>("/categories/", trending ? { trending: 1 } : undefined), staleTime: 5 * 60_000 });

export const useCategory = (slug?: string) =>
  useQuery({ queryKey: ["category", slug], queryFn: () => get<Category>(`/categories/${slug}/`), enabled: !!slug });

export const useCategoryIntel = (slug?: string) =>
  useQuery({ queryKey: ["category-intel", slug], queryFn: () => get<Intelligence[]>(`/categories/${slug}/intelligence/`), enabled: !!slug });

export const useIntelligence = (params: Record<string, unknown> = {}) =>
  useQuery({ queryKey: ["intelligence", params], queryFn: () => get<Paginated<Intelligence>>("/intelligence/", params), placeholderData: keepPreviousData });

export const useIntelligenceItem = (id?: string) =>
  useQuery({ queryKey: ["intelligence-item", id], queryFn: () => get<Intelligence>(`/intelligence/${id}/`), enabled: !!id });

export const usePublicReports = (params: Record<string, unknown> = {}) =>
  useQuery({ queryKey: ["reports", params], queryFn: () => get<Paginated<PublicReport>>("/reports/", params), placeholderData: keepPreviousData });

export const useMyReports = () =>
  useQuery({ queryKey: ["my-reports"], queryFn: () => get<Paginated<PrivateReport>>("/reports/mine/"), enabled: !!useAuth.getState().user });

export const useReport = (id?: string) =>
  useQuery({ queryKey: ["report", id], queryFn: () => get<PrivateReport>(`/reports/${id}/`), enabled: !!id });

export function usePosts(params: Record<string, unknown>) {
  return useInfiniteQuery({
    queryKey: ["posts", params],
    queryFn: ({ pageParam }) => (pageParam ? get<Paginated<Post>>(pageParam) : get<Paginated<Post>>("/posts/", params)),
    initialPageParam: "" as string,
    getNextPageParam: (last) => relativeNext(last.next) ?? undefined,
  });
}

export const usePost = (id?: string) => useQuery({ queryKey: ["post", id], queryFn: () => get<Post>(`/posts/${id}/`), enabled: !!id });
export const useComments = (id: string, enabled: boolean) =>
  useQuery({ queryKey: ["comments", id], queryFn: () => get<Comment[]>(`/posts/${id}/comments/`), enabled });

export const useNews = (params: Record<string, unknown> = {}) =>
  useQuery({ queryKey: ["news", params], queryFn: () => get<Paginated<News>>("/news/", params), placeholderData: keepPreviousData });

export const useVideos = (params: Record<string, unknown> = {}) =>
  useQuery({ queryKey: ["videos", params], queryFn: () => get<Paginated<Video>>("/videos/", params), placeholderData: keepPreviousData });

export const useArticles = (params: Record<string, unknown> = {}) =>
  useQuery({ queryKey: ["awareness", params], queryFn: () => get<Paginated<Article>>("/awareness/", params) });
export const useArticle = (slug?: string) =>
  useQuery({ queryKey: ["article", slug], queryFn: () => get<Article>(`/awareness/${slug}/`), enabled: !!slug });

export const useRecoveryGuides = () => useQuery({ queryKey: ["recovery"], queryFn: () => get<RecoveryGuide[]>("/recovery/"), staleTime: 5 * 60_000 });
export const useRecoveryGuide = (slug?: string, situation?: string) =>
  useQuery({ queryKey: ["recovery", slug, situation], queryFn: () => get<RecoveryGuide>(`/recovery/${slug}/`, situation ? { situation } : undefined), enabled: !!slug, placeholderData: keepPreviousData });

export const useStats = (params: Record<string, unknown>) =>
  useQuery({ queryKey: ["stats", params], queryFn: () => get<Stats>("/statistics/", params), placeholderData: keepPreviousData, refetchInterval: 60_000 });
export const useTrends = (params: Record<string, unknown>) =>
  useQuery({ queryKey: ["trends", params], queryFn: () => get<{ bucket: string; submissions: number; verified: number }[]>("/statistics/trends/", params), placeholderData: keepPreviousData, refetchInterval: 60_000 });

export const useAIStatus = () =>
  useQuery({ queryKey: ["ai-status"], queryFn: () => get<{ ai_available: boolean; ocr_available: boolean; provider: string | null }>("/ai/status/"), staleTime: 10 * 60_000 });

export const useNotifications = () =>
  useQuery({ queryKey: ["notifications"], queryFn: () => get<Paginated<Notification>>("/notifications/") });
export const useUnread = (enabled: boolean) =>
  useQuery({ queryKey: ["unread"], queryFn: () => get<{ count: number }>("/notifications/unread/"), enabled, refetchInterval: 60_000 });

export function usePostAction(postId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (action: "helpful" | "save") => api.post(`/posts/${postId}/${action}/`).then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["posts"] });
      qc.invalidateQueries({ queryKey: ["post", postId] });
    },
  });
}

// ---- Aggregated scam intelligence (v4)

export function useFeed(params: Record<string, unknown>) {
  return useInfiniteQuery({
    queryKey: ["feed", params],
    queryFn: ({ pageParam }) => (pageParam ? get<Paginated<FeedItem>>(pageParam) : get<Paginated<FeedItem>>("/feed/", params)),
    initialPageParam: "" as string,
    getNextPageParam: (last) => relativeNext(last.next) ?? undefined,
    refetchInterval: 5 * 60_000,
  });
}
export const useFeedItem = (id?: string) => useQuery({ queryKey: ["feed-item", id], queryFn: () => get<FeedItem>(`/feed/${id}/`), enabled: !!id });
export const useFeedHome = () => useQuery({ queryKey: ["feed-home"], queryFn: () => get<FeedHome>("/feed-home/"), refetchInterval: 5 * 60_000 });
export const useFeedStats = (days = 30) => useQuery({ queryKey: ["feed-stats", days], queryFn: () => get<FeedStats>("/feed-stats/", { days }) });
export const useSuspiciousUrls = (params: Record<string, unknown>) =>
  useQuery({ queryKey: ["suspicious-urls", params], queryFn: () => get<Paginated<SuspiciousUrl>>("/suspicious-urls/", params), placeholderData: keepPreviousData });
