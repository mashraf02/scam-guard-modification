import { useQueryClient } from "@tanstack/react-query";
import { Bookmark, EyeOff, Flag, HandHeart, MessageCircle, MoreHorizontal, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { CategoryChip, StatusBadge } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, Menu, MenuContent, MenuItem, MenuTrigger } from "@/components/ui/overlay";
import { Textarea } from "@/components/ui/primitives";
import { api, errorMessage } from "@/lib/api";
import { cn, timeAgo } from "@/lib/utils";
import { usePostAction } from "@/services/queries";
import { useAuth } from "@/store/auth";
import type { Post } from "@/types/api";
import { Comments } from "./Comments";

const REASONS = [["harmful", "Harmful or abusive"], ["inaccurate", "Inaccurate or misleading"], ["private_info", "Exposes private information"], ["spam", "Spam"], ["other", "Something else"]];

function FlagDialog({ post, open, onOpenChange }: { post: Post; open: boolean; onOpenChange: (v: boolean) => void }) {
  const [reason, setReason] = useState("");
  const [details, setDetails] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit() {
    if (!reason) return toast.error("Choose a reason");
    setBusy(true);
    try {
      await api.post(`/posts/${post.id}/flag/`, { reason, details });
      toast.success("Thanks. A moderator will review this post.");
      onOpenChange(false);
    } catch (e) { toast.error(errorMessage(e)); } finally { setBusy(false); }
  }
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent title="Report this post" description="Tell moderators what's wrong. The author won't see who reported it.">
        <div className="space-y-2" role="radiogroup">
          {REASONS.map(([v, l]) => (
            <label key={v} className={cn("flex cursor-pointer items-center gap-3 rounded-sg border p-3 text-sm", reason === v ? "border-primary/60 bg-primary/5" : "border-border")}>
              <input type="radio" name="reason" value={v} checked={reason === v} onChange={() => setReason(v)} className="accent-[var(--sg-primary)]" />{l}
            </label>
          ))}
          <Textarea placeholder="Anything else moderators should know" value={details} onChange={(e) => setDetails(e.target.value)} maxLength={500} />
          <div className="flex justify-end gap-2 pt-2"><Button onClick={submit} loading={busy}>Send report</Button></div>
        </div>
      </DialogContent>
    </Dialog>
  );
}

export function PostCard({ post, detail }: { post: Post; detail?: boolean }) {
  const user = useAuth((s) => s.user);
  const nav = useNavigate();
  const qc = useQueryClient();
  const act = usePostAction(post.id);
  const [showComments, setShowComments] = useState(!!detail);
  const [reveal, setReveal] = useState(!post.sensitive);
  const [flagOpen, setFlagOpen] = useState(false);
  const isPublic = ["community_reported", "verified", "disputed"].includes(post.status);
  const story = post.kind === "story";

  const requireUser = (fn: () => void) => () => (user ? fn() : nav(`/login?next=/community/${post.id}`));
  async function remove() {
    if (!confirm("Remove this post? It will be archived.")) return;
    await api.delete(`/posts/${post.id}/`);
    qc.invalidateQueries({ queryKey: ["posts"] });
    toast.success("Post removed");
  }

  return (
    <article className={cn("panel overflow-hidden", story && "border-l-2 border-l-secondary/60")}>
      <div className="flex items-center gap-3 px-[var(--sg-pad)] pt-[var(--sg-pad)]">
        <span className="grid size-9 place-items-center rounded-full border border-border bg-surface-2 text-[13px] font-semibold">
          {post.author.anonymous ? "?" : post.author.name[0]?.toUpperCase()}
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-sm font-medium">{post.author.name}</p>
          <p className="text-[12px] text-muted">{timeAgo(post.published_at || post.created_at)}{story && " · Victim story"}</p>
        </div>
        {!isPublic ? <StatusBadge status={post.status} /> : post.status !== "community_reported" && <StatusBadge status={post.status} />}
        <Menu>
          <MenuTrigger className="rounded-sg p-1.5 text-muted hover:bg-surface-2" aria-label="Post options"><MoreHorizontal className="size-4" /></MenuTrigger>
          <MenuContent>
            {isPublic && <MenuItem onSelect={requireUser(() => setFlagOpen(true))}><Flag /> Report post</MenuItem>}
            {post.is_mine && <MenuItem onSelect={remove}><Trash2 /> Remove</MenuItem>}
          </MenuContent>
        </Menu>
      </div>

      <div className="space-y-3 px-[var(--sg-pad)] py-3">
        {post.title && (
          detail ? <h1 className={cn("font-semibold leading-snug", story ? "font-display text-2xl" : "text-lg")}>{post.title}</h1>
            : <Link to={`/community/${post.id}`}><h3 className={cn("font-semibold leading-snug hover:text-primary", story ? "font-display text-xl" : "text-base")}>{post.title}</h3></Link>
        )}
        {!reveal ? (
          <div className="flex items-center justify-between gap-3 rounded-sg border border-warning/30 bg-warning/5 p-3 text-sm">
            <span className="flex items-center gap-2"><EyeOff className="size-4 text-warning" />This story describes distressing events.</span>
            <Button size="sm" variant="secondary" onClick={() => setReveal(true)}>Show</Button>
          </div>
        ) : (
          <>
            <p className={cn("whitespace-pre-line text-[14.5px] text-foreground/90", !detail && "line-clamp-6")}>{post.body}</p>
            {post.media.length > 0 && (
              <div className={cn("grid gap-1.5 overflow-hidden rounded-sg", post.media.length > 1 && "grid-cols-2")}>
                {post.media.map((m) => m.kind === "video"
                  ? <video key={m.id} src={m.url} controls preload="metadata" className="max-h-[420px] w-full bg-black" />
                  : <a key={m.id} href={m.url} target="_blank" rel="noreferrer"><img src={m.url} alt="Attached by the author" loading="lazy" className="max-h-[420px] w-full object-cover" /></a>)}
              </div>
            )}
            {post.media.some((m) => m.pending) && <p className="text-[12px] text-warning">Media is visible only to you until a moderator approves this post.</p>}
            {post.youtube_id && (
              <div className="aspect-video overflow-hidden rounded-sg border border-border">
                <iframe className="size-full" src={`https://www.youtube-nocookie.com/embed/${post.youtube_id}`} title="Linked YouTube video" allow="encrypted-media; picture-in-picture" allowFullScreen loading="lazy" />
              </div>
            )}
            {post.external_url && !post.youtube_id && (
              <a href={post.external_url} target="_blank" rel="noopener noreferrer nofollow" className="block truncate text-sm text-primary underline-offset-4 hover:underline">{post.external_url}</a>
            )}
          </>
        )}
        <div className="flex flex-wrap items-center gap-2">
          <CategoryChip category={post.category_detail} />
          {post.linked_report_code && <span className="font-mono text-[11px] text-muted">Linked report {post.linked_report_code}</span>}
        </div>
      </div>

      {isPublic && (
        <div className="flex items-center gap-1 border-t border-border px-[calc(var(--sg-pad)-6px)] py-1.5">
          <Button variant="ghost" size="sm" onClick={requireUser(() => act.mutate("helpful"))} aria-pressed={post.is_helpful}
            className={cn(post.is_helpful && "text-primary hover:text-primary")}>
            <HandHeart /> Helpful {post.helpful_count > 0 && <span className="font-mono">{post.helpful_count}</span>}
          </Button>
          <Button variant="ghost" size="sm" onClick={() => setShowComments((v) => !v)} aria-expanded={showComments}>
            <MessageCircle /> {post.comment_count > 0 ? post.comment_count : "Comment"}
          </Button>
          <Button variant="ghost" size="sm" className={cn("ml-auto", post.is_saved && "text-primary hover:text-primary")}
            onClick={requireUser(() => act.mutate("save", { onSuccess: (d) => toast.success(d.is_saved ? "Saved" : "Removed from saved") }))} aria-pressed={post.is_saved}>
            <Bookmark className={cn(post.is_saved && "fill-current")} /> {post.is_saved ? "Saved" : "Save"}
          </Button>
        </div>
      )}
      {showComments && isPublic && <Comments postId={post.id} />}
      <FlagDialog post={post} open={flagOpen} onOpenChange={setFlagOpen} />
    </article>
  );
}
