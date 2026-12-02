import * as React from "react";
import { cn } from "@/lib/utils";

export function Card({ className, ...p }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("panel", className)} {...p} />;
}
export function CardHeader({ className, ...p }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("flex items-start justify-between gap-3 px-[var(--sg-pad)] pt-[var(--sg-pad)]", className)} {...p} />;
}
export function CardTitle({ className, ...p }: React.HTMLAttributes<HTMLHeadingElement>) {
  return <h3 className={cn("text-[15px] font-semibold leading-tight", className)} {...p} />;
}
export function CardBody({ className, ...p }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("p-[var(--sg-pad)]", className)} {...p} />;
}

const badgeTones = {
  neutral: "border-border bg-surface-2 text-muted",
  primary: "border-primary/30 bg-primary/10 text-primary",
  secondary: "border-secondary/30 bg-secondary/10 text-secondary",
  danger: "border-danger/30 bg-danger/10 text-danger",
  warning: "border-warning/30 bg-warning/10 text-warning",
};
export function Badge({ tone = "neutral", className, ...p }: React.HTMLAttributes<HTMLSpanElement> & { tone?: keyof typeof badgeTones }) {
  return (
    <span className={cn("inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11.5px] font-medium leading-5", badgeTones[tone], className)} {...p} />
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-sg bg-surface-2", className)} aria-hidden />;
}

export function Separator({ className }: { className?: string }) {
  return <div role="separator" className={cn("h-px w-full bg-border", className)} />;
}

const fieldBase =
  "w-full rounded-sg border border-border bg-surface-2/60 px-3 text-sm text-foreground placeholder:text-muted/70 transition-colors focus:border-primary/60 focus:outline-none focus-visible:outline-none focus:ring-2 focus:ring-primary/20 aria-[invalid=true]:border-danger/70";

export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...p }, ref) => <input ref={ref} className={cn(fieldBase, "h-10", className)} {...p} />,
);
Input.displayName = "Input";

export const Textarea = React.forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement>>(
  ({ className, ...p }, ref) => <textarea ref={ref} className={cn(fieldBase, "min-h-24 py-2.5 leading-relaxed", className)} {...p} />,
);
Textarea.displayName = "Textarea";

export const Select = React.forwardRef<HTMLSelectElement, React.SelectHTMLAttributes<HTMLSelectElement>>(
  ({ className, children, ...p }, ref) => (
    <select ref={ref} className={cn(fieldBase, "h-10 appearance-none bg-[length:16px] bg-[right_10px_center] bg-no-repeat pr-9", className)}
      style={{ backgroundImage: "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23A6B2C5' stroke-width='2'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E\")" }}
      {...p}>
      {children}
    </select>
  ),
);
Select.displayName = "Select";

export function Field({ label, hint, error, children, htmlFor, optional }: {
  label: string; hint?: React.ReactNode; error?: string; children: React.ReactNode; htmlFor?: string; optional?: boolean;
}) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={htmlFor} className="flex items-baseline gap-2 text-[13px] font-medium text-foreground">
        {label}
        {optional && <span className="text-[11px] font-normal text-muted">Optional</span>}
      </label>
      {children}
      {error ? <p role="alert" className="text-[12.5px] text-danger">{error}</p> : hint ? <p className="text-[12.5px] text-muted">{hint}</p> : null}
    </div>
  );
}

// forwardRef so react-hook-form's register() can read the checkbox (it was silently ignored before).
export const Checkbox = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement> & { label: React.ReactNode; description?: string }>(
  ({ label, description, className, ...p }, ref) => (
    <label className={cn("flex cursor-pointer items-start gap-3 rounded-sg border border-border bg-surface-2/40 p-3 hover:border-primary/40", className)}>
      <input ref={ref} type="checkbox" className="mt-0.5 size-4 shrink-0 accent-[var(--sg-primary)]" {...p} />
      <span className="space-y-0.5">
        <span className="block text-sm text-foreground">{label}</span>
        {description && <span className="block text-[12.5px] text-muted">{description}</span>}
      </span>
    </label>
  ),
);
Checkbox.displayName = "Checkbox";

export function Switch({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <button type="button" role="switch" aria-checked={checked} aria-label={label} onClick={() => onChange(!checked)}
      className={cn("relative h-5 w-9 shrink-0 rounded-full border border-border transition-colors", checked ? "bg-primary" : "bg-surface-2")}>
      <span className={cn("absolute top-0.5 size-3.5 rounded-full transition-all", checked ? "left-[18px] bg-on-primary" : "left-0.5 bg-muted")} />
    </button>
  );
}

export function Segmented<T extends string>({ value, onChange, options, className, label }: {
  value: T; onChange: (v: T) => void; options: { value: T; label: string }[]; className?: string; label: string;
}) {
  return (
    <div role="radiogroup" aria-label={label} className={cn("no-scrollbar inline-flex max-w-full overflow-x-auto rounded-sg border border-border bg-surface p-0.5", className)}>
      {options.map((o) => (
        <button key={o.value} type="button" role="radio" aria-checked={value === o.value} onClick={() => onChange(o.value)}
          className={cn("shrink-0 whitespace-nowrap rounded-[calc(var(--sg-radius)*0.7)] px-3 py-1.5 text-[13px] font-medium transition-colors",
            value === o.value ? "bg-surface-2 text-foreground shadow-[inset_0_0_0_1px_var(--sg-border)]" : "text-muted hover:text-foreground")}>
          {o.label}
        </button>
      ))}
    </div>
  );
}
