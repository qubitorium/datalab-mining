import { useState } from 'preact/hooks';

interface Props {
  title: string;
  roc: {
    auc: number | null;
    mode: string | null;
    curve: { fpr: number; tpr: number }[];
    per_class: { class: string; auc: number; curve: { fpr: number; tpr: number }[] }[];
  };
}

const SERIES_VARS = ['var(--series-1)', 'var(--series-2)', 'var(--series-3)', 'var(--series-4)'];

export function RocCurveChart({ title, roc }: Props) {
  const [showPerClass, setShowPerClass] = useState(false);

  if (!roc || !roc.curve || roc.curve.length === 0) {
    return (
      <div class="glass-plate rounded-lg p-4 text-xs text-[var(--ink-secondary)]">
        Courbe ROC indisponible pour ce modèle.
      </div>
    );
  }

  const w = 420;
  const h = 280;
  const padL = 42;
  const padR = 18;
  const padT = 16;
  const padB = 34;
  const innerW = w - padL - padR;
  const innerH = h - padT - padB;

  const mapX = (x: number) => padL + x * innerW;
  const mapY = (y: number) => padT + innerH - y * innerH;

  const mainPath = roc.curve
    .map((pt, i) => `${i === 0 ? 'M' : 'L'} ${mapX(pt.fpr).toFixed(1)} ${mapY(pt.tpr).toFixed(1)}`)
    .join(' ');
  const areaPath = `${mainPath} L ${mapX(1).toFixed(1)} ${mapY(0).toFixed(1)} L ${mapX(0).toFixed(1)} ${mapY(0).toFixed(1)} Z`;

  return (
    <div class="glass-plate rounded-lg p-4 flex flex-col gap-3">
      <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] pb-2.5">
        <div>
          <h4 class="font-display text-sm font-bold text-[var(--ink-primary)]">{title}</h4>
          <p class="font-mono-data text-[11px] text-[var(--accent)] mt-0.5 tabular-nums">
            {roc.mode === 'micro_average' ? 'Micro-moyenne globale' : 'Binaire'} — AUC = {roc.auc?.toFixed(3) ?? '—'}
          </p>
        </div>

        {roc.per_class && roc.per_class.length > 0 && (
          <button
            type="button"
            onClick={() => setShowPerClass(!showPerClass)}
            class="dl-btn-ghost !py-1 !px-2.5 !text-[11px]"
          >
            {showPerClass ? 'Vue globale' : 'Détail par classe (OvR)'}
          </button>
        )}
      </div>

      <svg viewBox={`0 0 ${w} ${h}`} class="w-full h-auto overflow-visible" role="img" aria-label={title}>
        {[0, 0.25, 0.5, 0.75, 1].map((t) => (
          <g key={t}>
            <line x1={padL} x2={w - padR} y1={mapY(t)} y2={mapY(t)} stroke="var(--border-hairline)" stroke-dasharray="2 3" />
            <line x1={mapX(t)} x2={mapX(t)} y1={padT} y2={padT + innerH} stroke="var(--border-hairline)" stroke-dasharray="2 3" />
            <text x={padL - 6} y={mapY(t) + 3} text-anchor="end" class="font-mono-data" fill="var(--ink-muted)" font-size="9">
              {t.toFixed(2)}
            </text>
            <text x={mapX(t)} y={padT + innerH + 14} text-anchor="middle" class="font-mono-data" fill="var(--ink-muted)" font-size="9">
              {t.toFixed(2)}
            </text>
          </g>
        ))}

        {/* Random baseline */}
        <line
          x1={mapX(0)}
          y1={mapY(0)}
          x2={mapX(1)}
          y2={mapY(1)}
          stroke="var(--ink-muted)"
          stroke-dasharray="4 4"
          stroke-width="1.2"
        />

        {!showPerClass ? (
          <>
            <path d={areaPath} fill="var(--series-1)" fill-opacity="0.10" />
            <path d={mainPath} fill="none" stroke="var(--series-1)" stroke-width="2.2" />
          </>
        ) : (
          roc.per_class.map((cls, idx) => {
            const p = cls.curve
              .map((pt, i) => `${i === 0 ? 'M' : 'L'} ${mapX(pt.fpr).toFixed(1)} ${mapY(pt.tpr).toFixed(1)}`)
              .join(' ');
            const color = SERIES_VARS[idx % SERIES_VARS.length];
            return <path key={cls.class} d={p} fill="none" stroke={color} stroke-width="2" />;
          })
        )}

        <text x={padL + innerW / 2} y={h - 2} text-anchor="middle" class="font-mono-data" fill="var(--ink-secondary)" font-size="10">
          Taux de faux positifs (FPR)
        </text>
        <text
          x={12}
          y={padT + innerH / 2}
          transform={`rotate(-90 12 ${padT + innerH / 2})`}
          text-anchor="middle"
          class="font-mono-data"
          fill="var(--ink-secondary)"
          font-size="10"
        >
          Taux de vrais positifs (TPR)
        </text>
      </svg>

      {showPerClass && roc.per_class.length > 0 && (
        <div class="flex flex-wrap gap-3 pt-1 border-t border-[var(--border-hairline)] text-[11px] font-mono-data">
          {roc.per_class.map((cls, idx) => (
            <span key={cls.class} class="inline-flex items-center gap-1.5 text-[var(--ink-primary)]">
              <span class="inline-block w-3 h-0.5" style={{ backgroundColor: SERIES_VARS[idx % SERIES_VARS.length] }} />
              {cls.class} (AUC={cls.auc.toFixed(2)})
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
