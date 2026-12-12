import { useState } from 'preact/hooks';

interface Props {
  title: string;
  labels: string[];
  raw: number[][];
  normalized: number[][];
}

export function ConfusionMatrix({ title, labels, raw, normalized }: Props) {
  const [mode, setMode] = useState<'both' | 'raw' | 'norm'>('both');
  const maxRaw = Math.max(...raw.flat(), 1);

  return (
    <div class="glass-plate rounded-lg p-4 flex flex-col gap-3">
      <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] pb-2.5">
        <span class="font-display text-sm font-bold text-[var(--ink-primary)]">{title}</span>
        <div class="inline-flex rounded border border-[var(--border-hairline)] p-0.5 bg-[var(--bg-recessed)] text-[11px] font-mono-data">
          <button
            type="button"
            onClick={() => setMode('both')}
            class={`px-2 py-0.5 rounded cursor-pointer ${mode === 'both' ? 'bg-[var(--accent)] text-[var(--accent-ink)] font-semibold' : 'text-[var(--ink-secondary)]'}`}
          >
            Brut + %
          </button>
          <button
            type="button"
            onClick={() => setMode('raw')}
            class={`px-2 py-0.5 rounded cursor-pointer ${mode === 'raw' ? 'bg-[var(--accent)] text-[var(--accent-ink)] font-semibold' : 'text-[var(--ink-secondary)]'}`}
          >
            Brut
          </button>
          <button
            type="button"
            onClick={() => setMode('norm')}
            class={`px-2 py-0.5 rounded cursor-pointer ${mode === 'norm' ? 'bg-[var(--accent)] text-[var(--accent-ink)] font-semibold' : 'text-[var(--ink-secondary)]'}`}
          >
            Normalisée
          </button>
        </div>
      </div>

      <div class="overflow-x-auto">
        <table class="w-full border-collapse text-xs font-mono-data tabular-nums">
          <thead>
            <tr>
              <th class="p-2 text-left text-[10px] text-[var(--ink-muted)] border-b border-[var(--border-hairline)]">
                Réel \ Prédit
              </th>
              {labels.map((lbl) => (
                <th key={lbl} class="p-2 text-center text-[var(--ink-secondary)] font-medium border-b border-[var(--border-hairline)]">
                  {lbl}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {labels.map((rowLbl, i) => (
              <tr key={rowLbl}>
                <td class="p-2 text-left text-[var(--ink-primary)] font-medium border-r border-[var(--border-hairline)] whitespace-nowrap">
                  {rowLbl}
                </td>
                {labels.map((colLbl, j) => {
                  const valRaw = raw[i][j];
                  const valNorm = normalized[i][j];
                  const intensity = mode === 'raw' ? valRaw / maxRaw : valNorm;
                  const isDiag = i === j;
                  const bg = isDiag
                    ? `rgba(var(--heat-pos-rgb), ${(0.1 + intensity * 0.45).toFixed(2)})`
                    : valRaw > 0
                    ? `rgba(var(--heat-neg-rgb), ${(0.05 + intensity * 0.28).toFixed(2)})`
                    : 'transparent';
                  return (
                    <td
                      key={colLbl}
                      style={{ backgroundColor: bg }}
                      class={`p-2.5 text-center border border-[var(--border-hairline)] ${
                        isDiag ? 'font-bold text-[var(--ink-primary)]' : 'text-[var(--ink-secondary)]'
                      }`}
                    >
                      {mode === 'both' && (
                        <div class="flex flex-col leading-tight">
                          <span>{valRaw}</span>
                          <span class="text-[10px] text-[var(--ink-primary)] opacity-75">{(valNorm * 100).toFixed(1)}%</span>
                        </div>
                      )}
                      {mode === 'raw' && <span>{valRaw}</span>}
                      {mode === 'norm' && <span>{valNorm.toFixed(2)}</span>}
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
