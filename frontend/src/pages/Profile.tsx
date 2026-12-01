import { useQuery, useQueryClient } from "@tanstack/react-query";
import { MailWarning } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { EmptyState, PageHeader, StatusBadge } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Field, Input, Segmented, Select, Skeleton, Switch, Textarea } from "@/components/ui/primitives";
import { PostCard } from "@/features/community/PostCard";
import { api, errorMessage } from "@/lib/api";
import { DIVISIONS, formatDate } from "@/lib/utils";
import { useCategories, useMyReports, usePosts } from "@/services/queries";
import { useAuth } from "@/store/auth";
import type { Paginated, Post } from "@/types/api";

function ProfileForm() {
  const { user, setUser } = useAuth();
  const [f, setF] = useState({ display_name: user!.display_name, bio: user!.bio, division: user!.division, email_notifications: user!.email_notifications });
  const [busy, setBusy] = useState(false);
  async function save(e: React.FormEvent) {
    e.preventDefault(); setBusy(true);
    try { setUser((await api.patch("/users/me/", f)).data); toast.success("Profile saved"); } catch (x) { toast.error(errorMessage(x)); } finally { setBusy(false); }
  }
  return (
    <form onSubmit={save} className="panel max-w-xl space-y-4 p-6">
      {!user!.email_verified && (
        <div className="flex items-center justify-between gap-3 rounded-sg border border-warning/30 bg-warning/5 p-3 text-sm">
          <span className="flex items-center gap-2"><MailWarning className="size-4 text-warning" />Confirm your email to receive status updates.</span>
          <Button size="sm" variant="secondary" type="button" onClick={() => api.post("/auth/verify-email/resend/").then(() => toast.success("Verification email sent"))}>Resend</Button>
        </div>
      )}
      <Field label="Display name" htmlFor="dn" hint="Shown on posts unless you post anonymously"><Input id="dn" value={f.display_name} onChange={(e) => setF({ ...f, display_name: e.target.value })} maxLength={60} /></Field>
      <Field label="Short bio" htmlFor="bio" optional><Textarea id="bio" rows={3} value={f.bio} onChange={(e) => setF({ ...f, bio: e.target.value })} maxLength={280} /></Field>
      <Field label="Division" htmlFor="div" optional><Select id="div" value={f.division} onChange={(e) => setF({ ...f, division: e.target.value })}><option value="">Prefer not to say</option>{DIVISIONS.map((d) => <option key={d}>{d}</option>)}</Select></Field>
      <div className="flex items-center justify-between rounded-sg border border-border p-3 text-sm">Email me when my reports change status
        <Switch checked={f.email_notifications} onChange={(v) => setF({ ...f, email_notifications: v })} label="Email notifications" /></div>
      <div className="flex items-center justify-between"><span className="text-[12.5px] text-muted">{user!.email} · joined {formatDate(user!.date_joined)}</span><Button loading={busy}>Save</Button></div>
    </form>
  );
}

function MyReports() {
  const { data, isLoading } = useMyReports();
  if (isLoading) return <Skeleton className="h-40" />;
  if (!data?.results.length) return <EmptyState title="You haven't reported anything yet" action={<Button asChild><Link to="/report">Report a scam</Link></Button>} />;
  return (
    <ul className="divide-y divide-border rounded-sg border border-border bg-surface">
      {data.results.map((r) => (
        <li key={r.id}><Link to={`/me/reports/${r.id}`} className="flex flex-wrap items-center gap-3 p-4 hover:bg-surface-2/50">
          <span className="font-mono text-[12px] text-muted">{r.code}</span><span className="min-w-0 flex-1 truncate font-medium">{r.title}</span>
          <span className="text-[12px] text-muted">{formatDate(r.created_at)}</span><StatusBadge status={r.status} />
        </Link></li>
      ))}
    </ul>
  );
}

function MyPosts() {
  const { data, isLoading } = usePosts({ mine: 1 });
  const posts = data?.pages.flatMap((p) => p.results) || [];
  if (isLoading) return <Skeleton className="h-40" />;
  return posts.length ? <div className="max-w-2xl space-y-4">{posts.map((p) => <PostCard key={p.id} post={p} />)}</div> : <EmptyState title="No posts yet" />;
}

function Saved() {
  const { data, isLoading } = useQuery({ queryKey: ["saved"], queryFn: () => api.get<Paginated<Post>>("/posts/saved/").then((r) => r.data) });
  if (isLoading) return <Skeleton className="h-40" />;
  return data?.results.length ? <div className="max-w-2xl space-y-4">{data.results.map((p) => <PostCard key={p.id} post={p} />)}</div> : <EmptyState title="Nothing saved yet" body="Tap Save on a post to keep it here." />;
}

function Alerts() {
  const { data: cats } = useCategories();
  const qc = useQueryClient();
  const { data: subs } = useQuery({ queryKey: ["subs"], queryFn: () => api.get<string[]>("/notifications/subscriptions/").then((r) => r.data) });
  async function toggle(slug: string) { qc.setQueryData(["subs"], (await api.post("/notifications/subscriptions/", { category: slug })).data); }
  return (
    <div className="panel max-w-xl divide-y divide-border">
      <p className="p-4 text-sm text-muted">Get a notification when moderators publish new intelligence in these categories.</p>
      {cats?.map((c) => <div key={c.slug} className="flex items-center justify-between p-4 text-sm">{c.name}<Switch checked={!!subs?.includes(c.slug)} onChange={() => toggle(c.slug)} label={`Alerts for ${c.name}`} /></div>)}
    </div>
  );
}

const TABS = [{ value: "reports", label: "My reports" }, { value: "posts", label: "My posts" }, { value: "saved", label: "Saved" }, { value: "alerts", label: "Alerts" }, { value: "profile", label: "Profile" }] as const;
type Tab = (typeof TABS)[number]["value"];

export default function Profile() {
  const user = useAuth((s) => s.user)!;
  const [tab, setTab] = useState<Tab>("reports");
  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-10 sm:px-6">
      <PageHeader eyebrow="Your account" title={user.public_name} description={user.role !== "user" ? `Role: ${user.role}` : undefined} />
      <Segmented label="Profile sections" value={tab} onChange={setTab} options={[...TABS]} className="flex-wrap" />
      {tab === "reports" && <MyReports />}
      {tab === "posts" && <MyPosts />}
      {tab === "saved" && <Saved />}
      {tab === "alerts" && <Alerts />}
      {tab === "profile" && <ProfileForm />}
    </div>
  );
}
