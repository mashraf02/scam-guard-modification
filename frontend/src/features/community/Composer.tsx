import { useQueryClient } from "@tanstack/react-query";
import { ImagePlus, Link2, ShieldAlert, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Checkbox, Input, Select, Textarea } from "@/components/ui/primitives";
import { api, errorMessage, fieldErrors } from "@/lib/api";
import { cn } from "@/lib/utils";
import { useCategories } from "@/services/queries";

const MAX_FILES = 4;
const ACCEPT = "image/jpeg,image/png,image/webp,image/gif,video/mp4,video/webm,video/quicktime";

export function Composer({ kind }: { kind: "post" | "story" }) {
  const { data: cats } = useCategories();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ title: "", body: "", category: "", external_url: "", is_anonymous: false, sensitive: false });
  const [files, setFiles] = useState<File[]>([]);
  const [errs, setErrs] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const previews = useMemo(() => files.map((file) => ({ file, url: URL.createObjectURL(file) })), [files]);
  useEffect(() => () => previews.forEach((p) => URL.revokeObjectURL(p.url)), [previews]);
  const story = kind === "story";
  const hasPhone = /01[3-9]\d{8}/.test(f.body.replace(/[\s-]/g, ""));

  function pick(e: React.ChangeEvent<HTMLInputElement>) {
    const picked = Array.from(e.target.files || []);
    const tooBig = picked.find((x) => x.size > (x.type.startsWith("video") ? 40 : 8) * 1024 * 1024);
    if (tooBig) toast.error(`${tooBig.name} is too large (images 8 MB, videos 40 MB).`);
    setFiles((prev) => [...prev, ...picked.filter((x) => x !== tooBig)].slice(0, MAX_FILES));
    e.target.value = "";
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const local: Record<string, string> = {};
    if (!f.body.trim()) local.body = "Write what happened.";
    if (story && !f.title.trim()) local.title = "Stories need a title.";
    if (Object.keys(local).length) return setErrs(local);
    setBusy(true);
    setErrs({});
    const form = new FormData();
    form.append("kind", kind);
    Object.entries(f).forEach(([k, v]) => { if (v !== "") form.append(k, String(v)); });
    files.forEach((x) => form.append("uploads", x));
    try {
      const { data } = await api.post("/posts/", form);
      toast.success(data.status === "under_review" ? "Submitted. It'll appear once a moderator reviews it." : "Posted");
      setF({ title: "", body: "", category: "", external_url: "", is_anonymous: false, sensitive: false });
      setFiles([]);
      setOpen(false);
      qc.invalidateQueries({ queryKey: ["posts"] });
    } catch (err) {
      setErrs(fieldErrors(err));
      toast.error(errorMessage(err));
    } finally { setBusy(false); }
  }

  if (!open) {
    return (
      <button onClick={() => setOpen(true)} className="panel flex w-full items-center gap-3 p-[var(--sg-pad)] text-left text-muted hover:border-primary/40">
        <span className="grid size-9 place-items-center rounded-full bg-surface-2"><ShieldAlert className="size-4 text-primary" /></span>
        {story ? "Share your story to protect others" : "Warn others about a scam you've seen"}
      </button>
    );
  }
  return (
    <form onSubmit={submit} className="panel space-y-3 p-[var(--sg-pad)]" noValidate>
      <Input placeholder={story ? "Title of your story" : "Title (optional)"} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })}
        maxLength={160} aria-invalid={!!errs.title} aria-label="Title" />
      {errs.title && <p className="text-[12.5px] text-danger">{errs.title}</p>}
      <Textarea placeholder="What happened? Describe the method so others can recognise it." value={f.body}
        onChange={(e) => setF({ ...f, body: e.target.value })} rows={story ? 8 : 4} maxLength={6000} aria-invalid={!!errs.body} aria-label="Post text" autoFocus />
      {errs.body && <p className="text-[12.5px] text-danger">{errs.body}</p>}
      {hasPhone && <p className="rounded-sg border border-warning/30 bg-warning/5 px-3 py-2 text-[12.5px] text-warning">Phone numbers are hidden in public posts. Put a scammer's number in a private report instead.</p>}
      <div className="grid gap-2 sm:grid-cols-2">
        <Select value={f.category} onChange={(e) => setF({ ...f, category: e.target.value })} aria-label="Scam category">
          <option value="">Scam type</option>
          {cats?.map((c) => <option key={c.slug} value={c.slug}>{c.name}</option>)}
        </Select>
        <div className="relative">
          <Link2 className="pointer-events-none absolute left-3 top-3 size-4 text-muted" />
          <Input className="pl-9" placeholder="YouTube or news link" value={f.external_url} onChange={(e) => setF({ ...f, external_url: e.target.value })} aria-label="Link" aria-invalid={!!errs.external_url} />
        </div>
      </div>
      {previews.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {previews.map((p, i) => (
            <div key={i} className="relative size-20 overflow-hidden rounded-sg border border-border">
              {p.file.type.startsWith("video") ? <video src={p.url} className="size-full object-cover" muted /> : <img src={p.url} alt="" className="size-full object-cover" />}
              <button type="button" onClick={() => setFiles(files.filter((_, j) => j !== i))} className="absolute right-1 top-1 grid size-5 place-items-center rounded-full bg-black/70 text-white" aria-label="Remove file"><X className="size-3" /></button>
            </div>
          ))}
        </div>
      )}
      <div className="grid gap-2 sm:grid-cols-2">
        <Checkbox label="Post anonymously" description="Your name won't be shown publicly." checked={f.is_anonymous} onChange={(e) => setF({ ...f, is_anonymous: e.target.checked })} />
        {story && <Checkbox label="Add a content warning" description="Readers tap to reveal the story." checked={f.sensitive} onChange={(e) => setF({ ...f, sensitive: e.target.checked })} />}
      </div>
      <p className="text-[12.5px] text-muted">Blur personal details in screenshots. Posts are checked by a moderator before they appear.</p>
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3">
        <label className={cn("inline-flex cursor-pointer items-center gap-2 rounded-sg px-3 py-1.5 text-sm text-muted hover:bg-surface-2", files.length >= MAX_FILES && "pointer-events-none opacity-50")}>
          <ImagePlus className="size-4" /> Photo or short video
          <input type="file" accept={ACCEPT} multiple hidden onChange={pick} />
        </label>
        <div className="flex gap-2">
          <Button type="button" variant="ghost" onClick={() => setOpen(false)}>Cancel</Button>
          <Button type="submit" loading={busy}>Submit for review</Button>
        </div>
      </div>
    </form>
  );
}
