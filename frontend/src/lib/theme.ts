import type { ThemeTokens } from "@/types/api";

const FONTS: Record<ThemeTokens["font"], { sans: string; display: string }> = {
  wave: { sans: '"Geist", "Hind Siliguri", ui-sans-serif, system-ui, sans-serif', display: '"Bricolage Grotesque", "Hind Siliguri", sans-serif' },
  geist: { sans: '"Geist", "Hind Siliguri", ui-sans-serif, system-ui, sans-serif', display: '"Geist", "Hind Siliguri", sans-serif' },
  manrope: { sans: '"Manrope", "Hind Siliguri", ui-sans-serif, system-ui, sans-serif', display: '"Manrope", "Hind Siliguri", sans-serif' },
  inter: { sans: '"Inter", "Hind Siliguri", ui-sans-serif, system-ui, sans-serif', display: '"Inter", "Hind Siliguri", sans-serif' },
  editorial: { sans: '"Geist", "Hind Siliguri", ui-sans-serif, system-ui, sans-serif', display: '"Instrument Serif", Georgia, serif' },
};
const RADIUS = { sm: "6px", md: "10px", lg: "16px" };

function luminance(hex: string) {
  const n = parseInt(hex.slice(1), 16);
  const ch = (v: number) => {
    v /= 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * ch((n >> 16) & 255) + 0.7152 * ch((n >> 8) & 255) + 0.0722 * ch(n & 255);
}
export function contrast(a: string, b: string) {
  const [x, y] = [luminance(a), luminance(b)].sort((p, q) => q - p);
  return Math.round(((x + 0.05) / (y + 0.05)) * 100) / 100;
}
export const onColor = (bg: string) => (contrast(bg, "#0B1120") >= contrast(bg, "#FFFFFF") ? "#0B1120" : "#FFFFFF");

/** Tokens → CSS custom properties. Used for the whole document and for scoped Theme Studio previews. */
export function themeVars(t: ThemeTokens): Record<string, string> {
  const f = FONTS[t.font] ?? FONTS.geist;
  return {
    "--sg-background": t.background, "--sg-surface": t.surface, "--sg-surface-2": t.surface_2, "--sg-border": t.border,
    "--sg-primary": t.primary, "--sg-on-primary": t.on_primary || onColor(t.primary),
    "--sg-secondary": t.secondary, "--sg-on-secondary": t.on_secondary || onColor(t.secondary),
    "--sg-text": t.text, "--sg-text-muted": t.text_muted, "--sg-danger": t.danger,
    "--sg-on-danger": t.on_danger || onColor(t.danger), "--sg-warning": t.warning,
    "--sg-radius": RADIUS[t.radius] ?? RADIUS.md, "--sg-font-sans": f.sans, "--sg-font-display": f.display,
  };
}

export function applyTheme(t: ThemeTokens) {
  const root = document.documentElement;
  Object.entries(themeVars(t)).forEach(([k, v]) => root.style.setProperty(k, v));
  root.dataset.mode = t.mode;
  root.dataset.density = t.density;
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", t.background);
  try {
    localStorage.setItem("sg-theme", JSON.stringify(t));
  } catch {
    /* storage unavailable */
  }
}

export function cachedTheme(): ThemeTokens | null {
  try {
    return JSON.parse(localStorage.getItem("sg-theme") || "null");
  } catch {
    return null;
  }
}
