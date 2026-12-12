import type { NumericSummary } from '../studio/types';

interface Props {
  summary: NumericSummary;
}

export function HistogramChart({ summary }: Props) {
  const bins = summary.bins || [];
  if (bins.length === 0) {
    return (
      <div class="recessed-plate rounded-md p-4 text-xs font-mono-data text-[var(--ink-secondary)]">
        {summary.column} : aucune donnée numérique valide.
      </div>
    );
  }

  const maxCount = Math.max(...bins.map((b) => b.count), 1);
  const w = 320;
  const h = 132;
  const padL = 28;
  const padR = 8;
  const padT = 10;
  const padB = 22;
  const innerW = w - padL - padR;
  const innerH = h - padT - padB;
  const barW = innerW / bins.length;

  return (
    <div class="glass-plate rounded-lg p-4 flex flex-col gap-3">
      <div class="flex items-baseline justify-between gap-2 border-b border-[var(--border-hairline)] pb-2">
        <span class="font-mono-data text-xs font-semibold text-[var(--ink-primary)] truncate">
          {summary.column}
        </span>
        <span class="font-mono-data text-[11px] text-[var(--ink-secondary)] tabular-nums shrink-0">
          n={summary.count} | med={summary.median}
        </span>
      </div>

      <svg viewBox={`0 0 ${w} ${h}`} class="w-full h-auto overflow-visible" role="img" aria-label={`Histogramme ${summary.column}`}>
        {[0, 0.5, 1].map((frac) => {
          const y = padT + innerH * (1 - frac);
          const val = Math.round(maxCount * frac);
          return (
            <g key={frac}>
              <line x1={padL} x2={w - padR} y1={y} y2={y} stroke="var(--border-hairline)" stroke-dasharray="2 2" />
              <text x={padL - 5} y={y + 3} text-anchor="end" class="font-mono-data" fill="var(--ink-muted)" font-size="9">
                {val}
              </text>
            </g>
          );
        })}

        {bins.map((b, i) => {
          const bh = (b.count / maxCount) * innerH;
          const x = padL + i * barW + 1;
          const y = padT + innerH - bh;
          return (
            <rect
              key={i}
              x={x}
              y={y}
              width={Math.max(1, barW - 2)}
              height={Math.max(1, bh)}
              rx="1.5"
              fill="var(--series-2)"
              fill-opacity="0.82"
              stroke="var(--bg-canvas)"
              stroke-width="0.5"
            >
              <title>{`[${b.x0} ; ${b.x1}] : ${b.count} obs.`}</title>
            </rect>
          );
        })}

        <text x={padL} y={h - 5} text-anchor="start" class="font-mono-data" fill="var(--ink-secondary)" font-size="9">
          {summary.min}
        </text>
        <text x={w - padR} y={h - 5} text-anchor="end" class="font-mono-data" fill="var(--ink-secondary)" font-size="9">
          {summary.max}
        </text>
      </svg>

      <div class="grid grid-cols-5 gap-1 pt-1 border-t border-[var(--border-hairline)] text-[10px] font-mono-data tabular-nums">
        <div><span class="text-[var(--ink-muted)] block">MIN</span>{summary.min}</div>
        <div><span class="text-[var(--ink-muted)] block">Q1</span>{summary.q1}</div>
        <div><span class="text-[var(--ink-muted)] block">MED</span>{summary.median}</div>
        <div><span class="text-[var(--ink-muted)] block">Q3</span>{summary.q3}</div>
        <div><span class="text-[var(--ink-muted)] block">MAX</span>{summary.max}</div>
      </div>
    </div>
  );
}
