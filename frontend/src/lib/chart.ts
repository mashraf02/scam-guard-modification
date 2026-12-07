/** Shared Recharts styling. Colors come from the published theme tokens. */
export const chartTooltip = {
  background: "var(--sg-surface)", border: "1px solid var(--sg-border)",
  borderRadius: "var(--sg-radius)", color: "var(--sg-text)", fontSize: 12,
};

export const chartAxis = { stroke: "var(--sg-text-muted)", fontSize: 11, tickLine: false, axisLine: false } as const;
