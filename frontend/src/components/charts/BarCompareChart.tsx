interface ModelCompareItem {
  key: string;
  name: string;
  algorithm: string;
  accuracy: number;
  precision: number;
  recall: number;
  f1: number;
  roc_auc: number | null;
}

interface Props {
  models: ModelCompareItem[];
  bestKey: string | null;
}

const METRICS = [
  { key: 'accuracy', label: 'Exactitude', color: 'var(--series-1)' },
  { key: 'precision', label: 'Précision', color: 'var(--series-2)' },
  { key: 'recall', label: 'Rappel', color: 'var(--series-3)' },
  { key: 'f1', label: 'F1-Score', color: 'var(--series-4)' },
] as const;

export function BarCompareChart({ models, bestKey }: Props) {
  if (!models || models.length === 0) return null;

  const w = 640;
  const h = 250;
  const padL = 44;
  const padR = 16;
  const padT = 22;
  const padB = 42;
  const innerW = w - padL - padR;
  const innerH = h - padT - padB;
  const groupW = innerW / models.length;
  const barW = Math.min(24, (groupW - 24) / METRICS.length);

  return (
    <div class="glass-plate rounded-lg p-5 flex flex-col gap-4">
      <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] pb-3">
        <div>
          <h3 class="font-display text-base font-bold text-[var(--ink-primary)]">
            Arène comparative des modèles entraînés
          </h3>
          <p class="text-xs text-[var(--ink-secondary)]">
            Comparaison directe sur le même jeu de test (zéro fuite de données).
          </p>
        </div>
        <div class="flex flex-wrap items-center gap-3">
          {METRICS.map((m) => (
            <span key={m.key} class="inline-flex items-center gap-1.5 text-[11px] font-mono-data text-[var(--ink-secondary)]">
              <span class="inline-block w-2.5 h-2.5 rounded-xs" style={{ backgroundColor: m.color }} />
              {m.label}
            </span>
          ))}
        </div>
      </div>

      <svg viewBox={`0 0 ${w} ${h}`} class="w-full h-auto overflow-visible" role="img" aria-label="Comparaison des modèles">
        {[0, 0.25, 0.5, 0.75, 1].map((t) => {
          const y = padT + innerH - t * innerH;
          return (
            <g key={t}>
              <line x1={padL} x2={w - padR} y1={y} y2={y} stroke="var(--border-hairline)" stroke-dasharray="2 3" />
              <text x={padL - 6} y={y + 3} text-anchor="end" class="font-mono-data" fill="var(--ink-muted)" font-size="9.5">
                {(t * 100).toFixed(0)}%
              </text>
            </g>
          );
        })}

        {models.map((mod, gIdx) => {
          const gx = padL + gIdx * groupW;
          const totalBarsW = METRICS.length * (barW + 3);
          const startX = gx + (groupW - totalBarsW) / 2;
          const isBest = mod.key === bestKey;

          return (
            <g key={mod.key}>
              {METRICS.map((m, bIdx) => {
                const val = Number(mod[m.key] ?? 0);
                const bh = val * innerH;
                const x = startX + bIdx * (barW + 3);
                const y = padT + innerH - bh;
                return (
                  <g key={m.key}>
                    <rect x={x} y={y} width={barW} height={Math.max(1, bh)} rx="2" fill={m.color} fill-opacity="0.9">
                      <title>{`${mod.name} — ${m.label}: ${(val * 100).toFixed(1)}%`}</title>
                    </rect>
                    <text
                      x={x + barW / 2}
                      y={y - 4}
                      text-anchor="middle"
                      class="font-mono-data"
                      fill="var(--ink-secondary)"
                      font-size="8.5"
                    >
                      {(val * 100).toFixed(0)}
                    </text>
                  </g>
                );
              })}

              <text
                x={gx + groupW / 2}
                y={padT + innerH + 16}
                text-anchor="middle"
                class="font-mono-data"
                fill={isBest ? 'var(--accent)' : 'var(--ink-primary)'}
                font-size="10.5"
                font-weight={isBest ? '700' : '500'}
              >
                {mod.name}
              </text>
              {isBest && (
                <text
                  x={gx + groupW / 2}
                  y={padT + innerH + 30}
                  text-anchor="middle"
                  class="font-mono-data"
                  fill="var(--accent)"
                  font-size="8.5"
                >
                  MEILLEURE EXACTITUDE
                </text>
              )}
            </g>
          );
        })}
      </svg>
    </div>
  );
}
