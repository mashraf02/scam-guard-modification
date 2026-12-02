import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useEffect } from "react";
import { Toaster } from "sonner";
import { refreshSession } from "@/lib/api";
import { applyTheme, cachedTheme } from "@/lib/theme";
import { useSiteConfig } from "@/services/queries";
import { hasSessionHint, useAuth } from "@/store/auth";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: (n, e: unknown) => n < 1 && (e as { response?: { status: number } })?.response?.status !== 404, refetchOnWindowFocus: false, staleTime: 30_000 },
  },
});

const cached = cachedTheme();
if (cached) applyTheme(cached); // avoid a flash of the default theme on reload

function ThemeSync() {
  const { data } = useSiteConfig();
  useEffect(() => {
    if (data?.theme) applyTheme(data.theme);
    if (data?.site_name) document.title = data.site_name;
  }, [data]);
  return null;
}

function SessionBootstrap() {
  useEffect(() => {
    if (hasSessionHint()) refreshSession().finally(() => useAuth.getState().markReady());
    else useAuth.getState().markReady(); // anonymous visitor: no pointless 401 refresh request
  }, []);
  return null;
}

export function Providers({ children }: { children: React.ReactNode }) {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeSync />
      <SessionBootstrap />
      {children}
      <Toaster position="bottom-right" theme="system" toastOptions={{ style: { background: "var(--sg-surface)", border: "1px solid var(--sg-border)", color: "var(--sg-text)" } }} />
    </QueryClientProvider>
  );
}
