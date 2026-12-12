interface Series {
  key: string;
  label: string;
  color: string;
}

interface Props {
  title: string;
  subtitle?: string;
  xLabel: string;
  yLabel?: string;
  points: Record<string, number>[];
  xKey: string;
  series: Series[];
  highlightX?: number | null;
}

export function LineMetricChart({ title, subtitle, xLabel, yLabel = 'Score', points, xKey, series, highlightX }: Props) {
  if (!points || points.length === 0) return null;

  const w = 560;
  const h = 230;
  const padL = 44;
  const padR = 16;
  const padT = 18;
  const padB = 34;
  const innerW = w - padL - padR;
  const innerH = h - padT - padB;

  const allVals = points.flatMap((p) => series.map((s) => Number(p[s.key] ?? 0)));
  const minY = Math.max(0, Math.floor((Math.min(...allVals) - 0.05) * 10) / 10);
  const maxY = Math.min(1, Math.ceil((Math.max(...allVals) + 0.05) * 10) / 10);
  const ySpan = maxY - minY || 1;

  const xs = points.map((p) => Number(p[xKey]));
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  const xSpan = maxX - minX || 1;

  const mapX = (x: number) => (points.length === 1 ? padL + innerW / 2 : padL + ((x - minX) / xSpan) * innerW);
  const mapY = (y: number) => padT + innerH - ((y - minY) / ySpan) * innerH;

  const yTicks = [0, 0.25, 0.5, 0.75, 1].map((f) => minY + f * ySpan);

  return (
    <div class="glass-plate rounded-lg p-4 flex flex-col gap-3">
      <div class="flex flex-wrap items-baseline justify-between gap-2 border-b border-[var(--border-hairline)] pb-2">
        <div>
          <h4 class="font-display text-sm font-bold text-[var(--ink-primary)]">{title}</h4>
          {subtitle && <p class="text-xs text-[var(--ink-secondary)] mt-0.5">{subtitle}</p>}
        </div>
        <div class="flex flex-wrap items-center gap-3">
          {series.map((s) => (
            <span key={s.key} class="inline-flex items-center gap-1.5 text-[11px] font-mono-data text-[var(--ink-secondary)]">
              <span class="inline-block w-3 h-0.5" style={{ backgroundColor: s.color }} />
              {s.label}
            </span>
          ))}
        </div>
      </div>

      <svg viewBox={`0 0 ${w} ${h}`} class="w-full h-auto overflow-visible" role="img" aria-label={title}>
        {yTicks.map((val, i) => {
          const y = mapY(val);
          return (
            <g key={i}>
              <line x1={padL} x2={w - padR} y1={y} y2={y} stroke="var(--border-hairline)" stroke-dasharray="2 3" />
              <text x={padL - 6} y={y + 3} text-anchor="end" class="font-mono-data" fill="var(--ink-muted)" font-size="10">
                {val.toFixed(2)}
              </text>
            </g>
          );
        })}

        {highlightX != null && (
          <line
            x1={mapX(highlightX)}
            x2={mapX(highlightX)}
            y1={padT}
            y2={padT + innerH}
            stroke="var(--accent)"
            stroke-width="1"
            stroke-dasharray="4 3"
          />
        )}

        {series.map((s) => {
          const d = points
            .map((p, idx) => `${idx === 0 ? 'M' : 'L'} ${mapX(Number(p[xKey])).toFixed(1)} ${mapY(Number(p[s.key])).toFixed(1)}`)
            .join(' ');
          return (
            <g key={s.key}>
              <path d={d} fill="none" stroke={s.color} stroke-width="2" />
              {points.map((p, idx) => {
                const cx = mapX(Number(p[xKey]));
                const cy = mapY(Number(p[s.key]));
                const isBest = highlightX != null && Number(p[xKey]) === highlightX;
                return (
                  <circle
                    key={idx}
                    cx={cx}
                    cy={cy}
                    r={isBest ? 4.2 : 2.8}
                    fill={isBest ? 'var(--accent)' : s.color}
                    stroke="var(--bg-canvas)"
                    stroke-width="1"
                  >
                    <title>{`${xLabel}=${p[xKey]} | ${s.label}=${(Number(p[s.key]) * 100).toFixed(1)}%`}</title>
                  </circle>
                );
              })}
            </g>
          );
        })}

        {points.map((p, idx) => {
          const step = points.length > 12 ? Math.ceil(points.length / 10) : 1;
          if (idx % step !== 0 && idx !== points.length - 1) return null;
          return (
            <text
              key={idx}
              x={mapX(Number(p[xKey]))}
              y={padT + innerH + 15}
              text-anchor="middle"
              class="font-mono-data"
              fill="var(--ink-secondary)"
              font-size="10"
            >
              {p[xKey]}
            </text>
          );
        })}

        <text x={padL + innerW / 2} y={h - 2} text-anchor="middle" class="font-mono-data" fill="var(--ink-muted)" font-size="10">
          {xLabel}
        </text>
        <text
          x={12}
          y={padT + innerH / 2}
          transform={`rotate(-90 12 ${padT + innerH / 2})`}
          text-anchor="middle"
          class="font-mono-data"
          fill="var(--ink-muted)"
          font-size="10"
        >
          {yLabel}
        </text>
      </svg>
    </div>
  );
}
