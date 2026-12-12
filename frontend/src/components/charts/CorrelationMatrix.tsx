import { useState } from 'preact/hooks';
import type { CorrelationData } from '../studio/types';

interface Props {
  data: CorrelationData;
}

export function CorrelationMatrix({ data }: Props) {
  const [unit, setUnit] = useState<'pct' | 'dec'>('pct');
  const cols = data.columns || [];

  if (cols.length < 2) {
    return (
      <div class="glass-plate rounded-lg p-6 text-sm text-[var(--ink-secondary)]">
        {data.message || 'Moins de deux attributs numériques disponibles pour calculer la matrice de corrélation.'}
      </div>
    );
  }

  const values = unit === 'pct' ? data.matrix_pct : data.matrix;

  return (
    <div class="glass-plate rounded-lg p-5 flex flex-col gap-4">
      <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-hairline)] pb-3">
        <div>
          <h3 class="font-display text-base font-bold text-[var(--ink-primary)]">
            Matrice de corrélation (Pearson)
          </h3>
          <p class="text-xs text-[var(--ink-secondary)] mt-0.5">
            Affichage simultané en pourcentage (-100% à +100%) ou coefficient décimal (-1.00 à +1.00).
          </p>
        </div>

        <div class="inline-flex rounded-md border border-[var(--border-hairline)] p-0.5 bg-[var(--bg-recessed)]">
          <button
            type="button"
            onClick={() => setUnit('pct')}
            class={`px-3 py-1 rounded text-xs font-mono-data transition-colors cursor-pointer ${
              unit === 'pct'
                ? 'bg-[var(--accent)] text-[var(--accent-ink)] font-semibold'
                : 'text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
            }`}
          >
            Pourcentage (%)
          </button>
          <button
            type="button"
            onClick={() => setUnit('dec')}
            class={`px-3 py-1 rounded text-xs font-mono-data transition-colors cursor-pointer ${
              unit === 'dec'
                ? 'bg-[var(--accent)] text-[var(--accent-ink)] font-semibold'
                : 'text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
            }`}
          >
            Chiffres (-1..1)
          </button>
        </div>
      </div>

      {data.high_pairs.length > 0 && (
        <div class="recessed-plate rounded-md p-3 border-l-2 border-l-[var(--status-warn)] text-xs flex flex-col gap-1">
          <span class="font-mono-data uppercase tracking-wider text-[11px] text-[var(--status-warn)] font-semibold">
            Redondance détectée (|r| &gt;= 90%)
          </span>
          <div class="flex flex-wrap gap-3 text-[var(--ink-primary)] font-mono-data">
            {data.high_pairs.map((p, idx) => (
              <span key={idx}>
                {p.col_a} × {p.col_b} = {p.pct}% ({p.r})
              </span>
            ))}
          </div>
        </div>
      )}

      <div class="overflow-x-auto">
        <table class="border-collapse text-xs font-mono-data tabular-nums w-full">
          <thead>
            <tr>
              <th class="p-2 text-left text-[var(--ink-muted)] font-normal border-b border-[var(--border-hairline)]">
                Attribut
              </th>
              {cols.map((c) => (
                <th
                  key={c}
                  class="p-2 text-center text-[var(--ink-secondary)] font-medium border-b border-[var(--border-hairline)] whitespace-nowrap"
                >
                  {c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {cols.map((rowCol, i) => (
              <tr key={rowCol}>
                <td class="p-2 text-left text-[var(--ink-primary)] font-medium border-r border-[var(--border-hairline)] whitespace-nowrap">
                  {rowCol}
                </td>
                {cols.map((colName, j) => {
                  const r = data.matrix[i][j];
                  const absR = Math.min(1, Math.abs(r));
                  const bg =
                    r >= 0
                      ? `rgba(var(--heat-pos-rgb), ${(0.06 + absR * 0.42).toFixed(2)})`
                      : `rgba(var(--heat-neg-rgb), ${(0.06 + absR * 0.42).toFixed(2)})`;
                  const valText = unit === 'pct' ? `${values[i][j].toFixed(0)}%` : values[i][j].toFixed(2);
                  return (
                    <td
                      key={colName}
                      style={{ backgroundColor: bg }}
                      class={`p-2 text-center border border-[var(--border-hairline)] ${
                        i !== j && absR >= 0.9 ? 'ring-1 ring-inset ring-[var(--status-warn)] font-semibold' : ''
                      }`}
                      title={`${rowCol} × ${colName} : ${data.matrix[i][j]} (${data.matrix_pct[i][j]}%)`}
                    >
                      {valText}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
