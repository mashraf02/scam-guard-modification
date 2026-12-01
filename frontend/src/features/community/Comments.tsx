import { useQueryClient } from "@tanstack/react-query";
import { CornerDownRight } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Skeleton, Textarea } from "@/components/ui/primitives";
import { api, errorMessage } from "@/lib/api";
import { timeAgo } from "@/lib/utils";
import { useComments } from "@/services/queries";
import { useAuth } from "@/store/auth";
import type { Comment } from "@/types/api";

function CommentForm({ postId, parent, onDone }: { postId: string; parent?: string; onDone?: () => void }) {
  const [body, setBody] = useState("");
  const [busy, setBusy] = useState(false);
  const qc = useQueryClient();
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!body.trim()) return;
    setBusy(true);
    try {
      await api.post(`/posts/${postId}/comments/`, { body, parent });
      setBody("");
      qc.invalidateQueries({ queryKey: ["comments", postId] });
      qc.invalidateQueries({ queryKey: ["posts"] });
      onDone?.();
    } catch (err) { toast.error(errorMessage(err)); } finally { setBusy(false); }
  }
  return (
    <form onSubmit={submit} className="flex items-end gap-2">
      <Textarea value={body} onChange={(e) => setBody(e.target.value)} placeholder={parent ? "Write a reply" : "Add something helpful"}
        className="min-h-10 resize-none py-2" rows={1} maxLength={1500} aria-label="Comment" />
      <Button type="submit" size="sm" loading={busy} disabled={!body.trim()}>Post</Button>
    </form>
  );
}

function CommentItem({ c, replies, postId }: { c: Comment; replies: Comment[]; postId: string }) {
  const [replying, setReplying] = useState(false);
  const user = useAuth((s) => s.user);
  return (
    <li className="space-y-2">
      <div className="rounded-sg bg-surface-2/60 px-3 py-2">
        <p className="text-[13px]"><span className="font-medium">{c.author.name}</span> <span className="text-muted">· {timeAgo(c.created_at)}</span></p>
        <p className="mt-0.5 whitespace-pre-line text-sm text-foreground/90">{c.body}</p>
      </div>
      {user && !c.parent && <button onClick={() => setReplying((v) => !v)} className="ml-3 text-[12px] font-medium text-muted hover:text-foreground">Reply</button>}
      {(replies.length > 0 || replying) && (
        <ul className="ml-4 space-y-2 border-l border-border pl-3">
          {replies.map((r) => (
            <li key={r.id} className="flex gap-2">
              <CornerDownRight className="mt-2 size-3.5 shrink-0 text-muted" />
              <div className="rounded-sg bg-surface-2/40 px-3 py-2">
                <p className="text-[13px]"><span className="font-medium">{r.author.name}</span> <span className="text-muted">· {timeAgo(r.created_at)}</span></p>
                <p className="mt-0.5 text-sm text-foreground/90">{r.body}</p>
              </div>
            </li>
          ))}
          {replying && <li><CommentForm postId={postId} parent={c.id} onDone={() => setReplying(false)} /></li>}
        </ul>
      )}
    </li>
  );
}

export function Comments({ postId }: { postId: string }) {
  const { data, isLoading } = useComments(postId, true);
  const user = useAuth((s) => s.user);
  const top = (data || []).filter((c) => !c.parent);
  return (
    <div className="space-y-3 border-t border-border bg-background/30 p-[var(--sg-pad)]">
      {isLoading ? <Skeleton className="h-12" /> : top.length === 0 ? <p className="text-sm text-muted">No comments yet.</p> : (
        <ul className="space-y-3">{top.map((c) => <CommentItem key={c.id} c={c} postId={postId} replies={(data || []).filter((r) => r.parent === c.id)} />)}</ul>
      )}
      {user ? <CommentForm postId={postId} /> : <p className="text-sm text-muted"><Link to="/login" className="text-primary">Sign in</Link> to comment.</p>}
    </div>
  );
}
