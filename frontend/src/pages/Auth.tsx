import { zodResolver } from "@hookform/resolvers/zod";
import { CheckCircle2, XCircle } from "lucide-react";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { z } from "zod";
import { Logo } from "@/components/layout/SiteHeader";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/primitives";
import { api, errorMessage, fieldErrors } from "@/lib/api";
import { isModerator, useAuth } from "@/store/auth";

type Mode = "login" | "register" | "forgot" | "reset" | "verify";

const schemas = {
  login: z.object({ login: z.string().min(1, "Enter your username or email"), password: z.string().min(1, "Enter your password") }),
  register: z.object({
    username: z.string().regex(/^[\w.@+-]{3,30}$/, "3–30 letters, numbers or . _ -"),
    email: z.string().email("Enter a valid email"),
    password: z.string().min(8, "At least 8 characters"),
  }),
  forgot: z.object({ email: z.string().email("Enter a valid email") }),
  reset: z.object({ password: z.string().min(8, "At least 8 characters"), confirm: z.string() }).refine((d) => d.password === d.confirm, { path: ["confirm"], message: "Passwords don't match" }),
};

function Shell({ title, sub, children }: { title: string; sub?: string; children: React.ReactNode }) {
  return (
    <div className="mx-auto flex min-h-[70vh] max-w-sm flex-col justify-center px-4 py-12">
      <div className="mb-6 space-y-4"><Logo /><div><h1 className="text-2xl font-semibold">{title}</h1>{sub && <p className="mt-1 text-sm text-muted">{sub}</p>}</div></div>
      {children}
    </div>
  );
}

function Verify() {
  const [sp] = useSearchParams();
  const [state, setState] = useState<"loading" | "ok" | "error">("loading");
  const [msg, setMsg] = useState("");
  useEffect(() => {
    api.post("/auth/verify-email/", { uid: sp.get("uid"), token: sp.get("token") })
      .then(() => setState("ok")).catch((e) => { setMsg(errorMessage(e)); setState("error"); });
  }, [sp]);
  return (
    <Shell title={state === "ok" ? "Email confirmed" : state === "error" ? "Couldn't confirm email" : "Confirming…"} sub={msg}>
      {state === "ok" ? <CheckCircle2 className="size-10 text-primary" /> : state === "error" ? <XCircle className="size-10 text-danger" /> : null}
      <Button asChild className="mt-6"><Link to="/me">Go to your profile</Link></Button>
    </Shell>
  );
}

export default function Auth({ mode }: { mode: Mode }) {
  if (mode === "verify") return <Verify />;
  return <AuthForm key={mode} mode={mode} />;
}

function AuthForm({ mode }: { mode: Exclude<Mode, "verify"> }) {
  const nav = useNavigate();
  const [sp] = useSearchParams();
  const setSession = useAuth((s) => s.setSession);
  const [sent, setSent] = useState(false);
  const [formError, setFormError] = useState("");
  const next = sp.get("next") || "/";
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<Record<string, string>>({ resolver: zodResolver(schemas[mode] as z.ZodTypeAny) });

  async function onSubmit(v: Record<string, string>) {
    setFormError("");
    try {
      if (mode === "login" || mode === "register") {
        const { data } = await api.post(`/auth/${mode}/`, v);
        setSession(data.access, data.user);
        // Staff land on the control room; everyone else on the page they were heading to.
        const target = sp.get("next") || (isModerator(data.user) ? "/control" : "/");
        nav(target.startsWith("/") ? target : "/", { replace: true });
      } else if (mode === "forgot") {
        await api.post("/auth/password-reset/", v); setSent(true);
      } else {
        await api.post("/auth/password-reset/confirm/", { uid: sp.get("uid"), token: sp.get("token"), password: v.password });
        nav("/login", { replace: true });
      }
    } catch (e) {
      const fe = fieldErrors(e);
      Object.entries(fe).forEach(([k, m]) => setError(k, { message: m }));
      if (!Object.keys(fe).length || fe.non_field_errors) setFormError(errorMessage(e));
    }
  }

  const meta = {
    login: { title: "Sign in", sub: "Follow your reports, post warnings and save guides.", cta: "Sign in" },
    register: { title: "Create your account", sub: "Free. We only use your email for account and report updates.", cta: "Create account" },
    forgot: { title: "Reset your password", sub: "We'll email you a link if an account exists.", cta: "Send reset link" },
    reset: { title: "Choose a new password", sub: undefined, cta: "Save password" },
  }[mode];

  if (sent) return <Shell title="Check your email" sub="If that address has an account, a reset link is on its way. It expires in a few days."><Button asChild variant="secondary"><Link to="/login">Back to sign in</Link></Button></Shell>;

  return (
    <Shell title={meta.title} sub={meta.sub}>
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
        {mode === "login" && <>
          <Field label="Username or email" htmlFor="login" error={errors.login?.message as string}><Input id="login" autoComplete="username" {...register("login")} aria-invalid={!!errors.login} /></Field>
          <Field label="Password" htmlFor="password" error={errors.password?.message as string}><Input id="password" type="password" autoComplete="current-password" {...register("password")} aria-invalid={!!errors.password} /></Field>
        </>}
        {mode === "register" && <>
          <Field label="Username" htmlFor="username" error={errors.username?.message as string}><Input id="username" autoComplete="username" {...register("username")} aria-invalid={!!errors.username} /></Field>
          <Field label="Email" htmlFor="email" error={errors.email?.message as string}><Input id="email" type="email" autoComplete="email" {...register("email")} aria-invalid={!!errors.email} /></Field>
          <Field label="Password" htmlFor="password" error={errors.password?.message as string} hint="At least 8 characters. Avoid common passwords."><Input id="password" type="password" autoComplete="new-password" {...register("password")} aria-invalid={!!errors.password} /></Field>
        </>}
        {mode === "forgot" && <Field label="Email" htmlFor="email" error={errors.email?.message as string}><Input id="email" type="email" {...register("email")} /></Field>}
        {mode === "reset" && <>
          <Field label="New password" htmlFor="password" error={errors.password?.message as string}><Input id="password" type="password" autoComplete="new-password" {...register("password")} /></Field>
          <Field label="Confirm password" htmlFor="confirm" error={errors.confirm?.message as string}><Input id="confirm" type="password" autoComplete="new-password" {...register("confirm")} /></Field>
        </>}
        {formError && <p role="alert" className="rounded-sg border border-danger/30 bg-danger/5 p-3 text-sm text-danger">{formError}</p>}
        <Button type="submit" className="w-full" size="lg" loading={isSubmitting}>{meta.cta}</Button>
      </form>
      <div className="mt-6 space-y-2 text-center text-sm text-muted">
        {mode === "login" && <><p><Link to="/forgot-password" className="text-primary">Forgot password?</Link></p><p>New here? <Link to={`/register?next=${encodeURIComponent(next)}`} className="text-primary">Create an account</Link></p></>}
        {mode === "register" && <p>Already have an account? <Link to={`/login?next=${encodeURIComponent(next)}`} className="text-primary">Sign in</Link></p>}
        {mode === "register" && <p className="text-[12px]">By creating an account you agree to the <Link to="/legal/terms" className="underline">terms</Link> and <Link to="/legal/privacy" className="underline">privacy policy</Link>.</p>}
      </div>
    </Shell>
  );
}
