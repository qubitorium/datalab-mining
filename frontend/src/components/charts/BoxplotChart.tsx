import type { BoxplotItem } from '../studio/types';

interface Props {
  item: BoxplotItem;
  titleSuffix?: string;
  accentSeries?: '1' | '2' | '3';
}

export function BoxplotChart({ item, titleSuffix, accentSeries = '1' }: Props) {
  const w = 320;
  const h = 112;
  const padL = 16;
  const padR = 16;
  const innerW = w - padL - padR;

  const minVal = Math.min(item.min, item.whisker_low);
  const maxVal = Math.max(item.max, item.whisker_high);
  const span = maxVal - minVal || 1;
  const mapX = (v: number) => padL + ((v - minVal) / span) * innerW;

  const xWLow = mapX(item.whisker_low);
  const xWHigh = mapX(item.whisker_high);
  const xQ1 = mapX(item.q1);
  const xMed = mapX(item.median);
  const xQ3 = mapX(item.q3);
  const boxW = Math.max(2, xQ3 - xQ1);
  const midY = 46;
  const boxH = 30;
  const strokeVar = `var(--series-${accentSeries})`;

  return (
    <div class="glass-plate rounded-lg p-4 flex flex-col gap-2">
      <div class="flex items-center justify-between gap-2">
        <span class="font-mono-data text-xs font-semibold text-[var(--ink-primary)] truncate">
          {item.column} {titleSuffix ? <span class="text-[var(--ink-secondary)] font-normal">{titleSuffix}</span> : null}
        </span>
        <span
          class={`font-mono-data text-[11px] px-2 py-0.5 rounded border tabular-nums ${
            item.outlier_count > 0
              ? 'border-[var(--status-warn)] text-[var(--status-warn)]'
              : 'border-[var(--border-hairline)] text-[var(--ink-secondary)]'
          }`}
        >
          {item.outlier_count} outlier(s) ({item.outlier_pct}%)
        </span>
      </div>

      <svg viewBox={`0 0 ${w} ${h}`} class="w-full h-auto overflow-visible" role="img" aria-label={`Boxplot ${item.column}`}>
        <line x1={padL} x2={w - padR} y1={midY} y2={midY} stroke="var(--border-hairline)" />

        {/* Whiskers */}
        <line x1={xWLow} x2={xQ1} y1={midY} y2={midY} stroke={strokeVar} stroke-width="1.5" />
        <line x1={xQ3} x2={xWHigh} y1={midY} y2={midY} stroke={strokeVar} stroke-width="1.5" />
        <line x1={xWLow} x2={xWLow} y1={midY - 9} y2={midY + 9} stroke={strokeVar} stroke-width="1.5" />
        <line x1={xWHigh} x2={xWHigh} y1={midY - 9} y2={midY + 9} stroke={strokeVar} stroke-width="1.5" />

        {/* IQR Box */}
        <rect
          x={xQ1}
          y={midY - boxH / 2}
          width={boxW}
          height={boxH}
          fill={strokeVar}
          fill-opacity="0.18"
          stroke={strokeVar}
          stroke-width="1.6"
          rx="2"
        />

        {/* Median line */}
        <line x1={xMed} x2={xMed} y1={midY - boxH / 2} y2={midY + boxH / 2} stroke="var(--ink-primary)" stroke-width="2" />

        {/* Outliers */}
        {item.outlier_values.map((ov, i) => (
          <circle
            key={i}
            cx={mapX(ov)}
            cy={midY}
            r="2.6"
            fill="var(--status-warn)"
            fill-opacity="0.85"
          >
            <title>{`Outlier : ${ov}`}</title>
          </circle>
        ))}

        {/* Axis labels */}
        <text x={padL} y={h - 14} text-anchor="start" class="font-mono-data" fill="var(--ink-muted)" font-size="9">
          min {item.min}
        </text>
        <text x={xMed} y={midY - boxH / 2 - 6} text-anchor="middle" class="font-mono-data" fill="var(--ink-primary)" font-size="9">
          med {item.median}
        </text>
        <text x={w - padR} y={h - 14} text-anchor="end" class="font-mono-data" fill="var(--ink-muted)" font-size="9">
          max {item.max}
        </text>
        <text x={w / 2} y={h - 2} text-anchor="middle" class="font-mono-data" fill="var(--ink-secondary)" font-size="9">
          Bornes IQR : [{item.lower_bound} ; {item.upper_bound}]
        </text>
      </svg>
    </div>
  );
}
