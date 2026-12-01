import { useQueryClient } from "@tanstack/react-query";
import { Bell } from "lucide-react";
import { Link } from "react-router-dom";
import { EmptyState, PageHeader } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { cn, timeAgo } from "@/lib/utils";
import { useNotifications } from "@/services/queries";

export default function Notifications() {
  const { data, isLoading } = useNotifications();
  const qc = useQueryClient();
  const refresh = () => { qc.invalidateQueries({ queryKey: ["notifications"] }); qc.invalidateQueries({ queryKey: ["unread"] }); };
  return (
    <div className="mx-auto max-w-2xl space-y-6 px-4 py-10 sm:px-6">
      <PageHeader eyebrow="Notifications" title="Updates for you"
        actions={<Button variant="secondary" size="sm" onClick={() => api.post("/notifications/read_all/").then(refresh)}>Mark all as read</Button>} />
      {isLoading ? <Skeleton className="h-60" /> : !data?.results.length ? <EmptyState icon={Bell} title="You're all caught up" body="Report status changes, replies and category alerts will show up here." /> : (
        <ul className="divide-y divide-border rounded-sg border border-border bg-surface">
          {data.results.map((n) => (
            <li key={n.id}>
              <Link to={n.link || "#"} onClick={() => !n.is_read && api.post(`/notifications/${n.id}/read/`).then(refresh)} className="flex gap-3 p-4 hover:bg-surface-2/50">
                <span className={cn("mt-2 size-2 shrink-0 rounded-full", n.is_read ? "bg-transparent" : "bg-primary")} aria-label={n.is_read ? undefined : "Unread"} />
                <div className="min-w-0"><p className={cn("text-sm", !n.is_read && "font-medium")}>{n.title}</p>{n.body && <p className="text-[13px] text-muted">{n.body}</p>}<p className="mt-1 text-[12px] text-muted">{timeAgo(n.created_at)}</p></div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
