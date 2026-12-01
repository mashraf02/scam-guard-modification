/** Original pixel motif: a deterministic field of small squares in the theme's two accent colours. */
import { useMemo } from "react";
import { cn } from "@/lib/utils";

function rng(seed: number) {
  return () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;
}

export function PixelField({ cols = 18, rows = 10, seed = 7, className, density = 0.42, fade = true }: {
  cols?: number; rows?: number; seed?: number; className?: string; density?: number; fade?: boolean;
}) {
  const cells = useMemo(() => {
    const r = rng(seed);
    const out: { x: number; y: number; c: string; o: number }[] = [];
    for (let y = 0; y < rows; y++)
      for (let x = 0; x < cols; x++) {
        // denser toward the top-right corner, fading out to the bottom-left
        const bias = (x / cols) * 0.6 + (1 - y / rows) * 0.4;
        if (r() < density * bias * 1.6) out.push({ x, y, c: r() > 0.55 ? "var(--sg-secondary)" : "var(--sg-primary)", o: 0.18 + r() * 0.75 });
      }
    return out;
  }, [cols, rows, seed, density]);
  return (
    <svg viewBox={`0 0 ${cols * 10} ${rows * 10}`} className={cn("pointer-events-none", className)} aria-hidden preserveAspectRatio="xMaxYMin meet"
      style={fade ? { maskImage: "linear-gradient(to right, transparent, #000 45%)", WebkitMaskImage: "linear-gradient(to right, transparent, #000 45%)" } : undefined}>
      {cells.map((p, i) => <rect key={i} x={p.x * 10 + 1} y={p.y * 10 + 1} width={8} height={8} rx={1.5} fill={p.c} opacity={p.o} />)}
    </svg>
  );
}

/** Pixel shield used as the brand mark. */
export function PixelShield({ className }: { className?: string }) {
  const map = ["0111110", "1111111", "1110111", "1101011", "1110111", "0111110", "0011100", "0001000"];
  return (
    <svg viewBox="0 0 70 80" className={className} aria-hidden>
      {map.flatMap((row, y) => [...row].map((v, x) => v === "1" ? (
        <rect key={`${x}-${y}`} x={x * 10 + 1} y={y * 10 + 1} width={8} height={8} rx={1.6}
          fill={(x + y) % 3 === 0 ? "var(--sg-secondary)" : "var(--sg-primary)"} opacity={y === 2 || y === 3 || y === 4 ? (x === 3 ? 1 : 0.9) : 1} />
      ) : null))}
    </svg>
  );
}
