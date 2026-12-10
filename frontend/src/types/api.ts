export type Paginated<T> = { count: number; next: string | null; previous: string | null; results: T[] };

export type ThemeTokens = {
  mode: "dark" | "light";
  background: string; surface: string; surface_2: string; border: string; primary: string; secondary: string;
  text: string; text_muted: string; danger: string; warning: string;
  font: "wave" | "geist" | "manrope" | "inter" | "editorial"; radius: "sm" | "md" | "lg"; density: "compact" | "comfortable";
  on_primary?: string; on_secondary?: string; on_danger?: string;
};

export type HomeSection = { key: string; title: string; description: string; is_enabled: boolean; order: number; config: Record<string, unknown> };

export type SiteConfig = {
  site_name: string; tagline: string; contact_email: string; footer_note: string; stats_disclosure: string;
  theme: ThemeTokens; homepage: HomeSection[]; preview: boolean;
};

export type User = {
  id: string; username: string; email: string; display_name: string; public_name: string; bio: string;
  avatar: string | null; division: string; role: "user" | "moderator" | "analyst" | "admin"; email_verified: boolean;
  email_notifications: boolean; date_joined: string;
};

export type CategoryMini = { slug: string; name: string; icon: string; color: string };
export type Category = CategoryMini & {
  short: string; description: string; tactics: string[]; warning_signs: string[]; prevention: string[];
  is_featured: boolean; order: number; report_count: number; recent_count: number;
};

export type Intelligence = {
  id: string; title: string; summary: string; explanation: string; category: CategoryMini | null;
  warning_signs: string[]; prevention: string[]; source_type: string;
  source_refs: { title: string; url: string; publisher?: string; date?: string }[];
  source_date: string | null; ai_generated: boolean; ai_model: string; generated_at: string | null;
  review_status: string; published_at: string | null;
};

export type Status = "submitted" | "under_review" | "community_reported" | "verified" | "disputed" | "rejected" | "archived";

export type PublicReport = {
  id: string; category: CategoryMini; title: string; summary: string; division: string; district: string;
  channel: string; channel_label: string; amount_lost_self_reported: string | null; status: Status; status_label: string;
  incident_code: string | null; reporter_name: string; created_at: string;
};

export type PrivateReport = {
  id: string; code: string; category: CategoryMini; title: string; description: string; public_summary: string;
  incident_date: string | null; division: string; district: string; location_note: string; channel: string;
  channel_label: string; amount_lost: string | null; indicator: string; display_anonymous: boolean;
  consent_publish: boolean; status: Status; status_label: string; incident_code: string | null; pii_flags: string[];
  evidence: { id: string; original_name: string; kind: string; size: number; scan_status: string; created_at: string }[];
  history: { to_status: Status; to_label: string; note: string; at: string }[];
  reporter_name: string; created_at: string; reviewed_at: string | null;
};

export type Post = {
  id: string; kind: "post" | "story"; category: string | null; category_detail: CategoryMini | null; title: string;
  body: string; external_url: string; youtube_id: string; is_anonymous: boolean; sensitive: boolean; status: Status;
  status_label: string; author: { name: string; avatar: string | null; anonymous: boolean };
  media: { id: string; kind: "image" | "video"; url: string; pending: boolean }[];
  helpful_count: number; comment_count: number; is_helpful: boolean; is_saved: boolean; is_mine: boolean;
  linked_report_code: string | null; published_at: string | null; created_at: string; pii_flags?: string[];
};

export type Comment = { id: string; parent: string | null; author: { name: string; avatar: string | null }; body: string; is_mine: boolean; created_at: string };

export type News = {
  id: string; publisher: string; title: string; url: string; description: string; image_url: string;
  published_at: string | null; category: CategoryMini | null; ai_summary: string; warning_signs: string[];
  prevention: string[]; ai_model: string; ai_generated_at: string | null; ai_label: string | null;
};

export type Video = {
  id: string; video_id: string; title: string; channel_title: string; description: string; thumbnail: string;
  published_at: string | null; url: string; embeddable: boolean; available: boolean; category: CategoryMini | null;
  ai_summary: string; warning_signs: string[]; ai_model: string;
};

export type Article = {
  slug: string; title: string; kind: string; category: CategoryMini | null; summary: string; reading_minutes: number;
  is_featured: boolean; updated_at: string; body?: string; sources?: { title: string; url: string }[];
};

export type RecoveryGuide = {
  slug: string; provider: string; title: string; summary: string; situations: { key: string; label: string }[];
  official_url: string; official_label: string; icon: string;
  steps?: { id: number; phase: string; phase_label: string; situations: string[]; text: string; detail: string; link: string; link_label: string }[];
  never_share?: string[];
};

export type Stats = {
  period: { start: string | null; end: string };
  metrics: Record<"total_submissions" | "duplicate_linked" | "distinct_incidents" | "verified_incidents" | "awaiting_review" | "reported_loss" | "confirmed_loss", number>;
  by_category: { category__slug: string; category__name: string; category__color: string; count: number }[];
  by_channel: { channel: string; label: string; count: number }[];
  by_status: { status: string; label: string; count: number }[];
  by_division: { division: string; count: number }[];
  by_district: { district: string; count: number }[];
  by_source: { source: string; label: string; count: number }[];
  definitions: Record<string, string>;
  min_group_size: number;
  generated_at: string;
};

export type Signal = { weight: number; severity: string; label: string; detail: string; spans: [number, number][] };
export type Analysis = {
  risk_level: "low" | "medium" | "high"; score: number; signals: Signal[]; potential_category: { slug: string; name: string } | null;
  explanation: string; recommended_actions: string[]; limitations: string; ai_generated: boolean; provider: string;
  model: string; analyzed_at: string; ai_note?: string; extracted_text?: string;
};

export type Notification = { id: number; kind: string; title: string; body: string; link: string; is_read: boolean; created_at: string };

// ---- Aggregated scam intelligence (v4)
export type PublishLabel = "source" | "ai_detected" | "verified" | "community" | "";
export interface FeedAttributes {
  platform?: string[]; target_audience?: string[]; method?: string[]; warning_signs?: string[]; keywords?: string[];
  financial_risk?: { level: "high" | "medium" | "low" | "unknown"; max_amount_bdt: number | null }; country?: string; language?: string;
}
export interface FeedItem {
  id: string; title: string; original_title: string; summary: string; summary_method: string; url: string;
  source_name: string; source_type: string; source_platform: string; author: string; published_at: string | null;
  collected_at: string; category: CategoryMini | null; language: string; relevance: number; confidence: number;
  label: PublishLabel; verification_status: "unverified" | "under_review" | "verified" | "disputed" | "rejected";
  attributes: FeedAttributes; tags: string[]; thumbnail_url: string; video_id: string; embeddable: boolean; embed_url: string; is_demo: boolean;
  also_reported_by: string[]; evidence_refs: string[];
}
export interface SuspiciousUrl {
  id?: number; defanged: string; domain: string; threat_type: string; target_brand: string; sources: string[];
  first_seen: string; last_seen?: string; is_online?: boolean | null;
}
export interface FeedHome {
  counts: { published: number; last_24h: number; sources: number; suspicious_urls: number };
  latest: FeedItem[]; ai_detected: FeedItem[]; official: FeedItem[]; news: FeedItem[]; videos: FeedItem[]; social: FeedItem[];
  trending_categories: (CategoryMini & { count: number })[];
  by_source: { source_name: string; source_type: string; n: number; latest: FeedItem[] }[];
  most_reported: { slug: string; name: string; count: number }[];
  suspicious_urls: SuspiciousUrl[];
  awareness: { slug: string; title: string; summary: string; kind: string }[];
}
export interface FeedStats {
  total: number; window_days: number;
  by_category: { category__slug: string; category__name: string; category__color: string; n: number }[];
  by_source_type: { source_type: string; n: number }[]; by_language: { language: string; n: number }[];
  by_label: { publish_label: string; n: number }[]; per_day: { date: string; n: number }[];
  top_sources: { source_name: string; n: number }[];
}
export interface UrlCheck {
  url: string; domain: string; verdict: "dangerous" | "suspicious" | "no_known_threats"; score: number;
  listed: SuspiciousUrl | null; same_domain_listed: number; note: string;
  signals: { weight: number; severity: string; label: string; detail: string }[];
  services: { service: string; status: "clean" | "flagged" | "unknown" | "not_configured" | "error"; detail?: unknown }[];
}
