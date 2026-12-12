import { useEffect, useRef, useState } from 'preact/hooks';
import { apiFetch } from './api';
import type { FeatureSchema, PipelineStatus, PredictionItem } from './types';

interface Props {
  status: PipelineStatus | null;
  onError: (msg: string) => void;
}

export function StepPredict({ status, onError }: Props) {
  const [mode, setMode] = useState<'single' | 'batch'>('single');
  const [schema, setSchema] = useState<{
    target_col: string;
    classes: string[];
    features: FeatureSchema[];
    trained_models: { key: string; name: string; algorithm: string }[];
  } | null>(null);

  const [inputs, setInputs] = useState<Record<string, string | number>>({});
  const [modelKey, setModelKey] = useState('all');
  const [batchModelKey, setBatchModelKey] = useState('');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{
    predictions: PredictionItem[];
    transformed_row: Record<string, number>;
    warnings: string[];
  } | null>(null);

  const [batchResult, setBatchResult] = useState<{
    model_name: string;
    total_rows: number;
    columns: string[];
    preview: Record<string, unknown>[];
    class_counts: { class: string; count: number }[];
    csv_text: string;
    warnings: string[];
  } | null>(null);

  const batchInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!status?.split_locked || status.trained_model_keys.length === 0) {
      setSchema(null);
      return;
    }
    loadSchema();
  }, [status?.split_locked, status?.trained_model_keys.join(',')]);

  async function loadSchema() {
    try {
      const res = await apiFetch<any>('/api/predict/schema');
      setSchema(res);
      const trainedKeys: string[] = (res.trained_models || []).map((m: any) => m.key);
      if (trainedKeys.length > 0 && !trainedKeys.includes(batchModelKey)) {
        setBatchModelKey(trainedKeys[0]);
      }
      if (modelKey !== 'all' && !trainedKeys.includes(modelKey)) {
        setModelKey('all');
      }
      const defaults: Record<string, string | number> = {};
      for (const f of res.features as FeatureSchema[]) {
        if (f.kind === 'numeric') {
          defaults[f.name] = f.median ?? 0;
        } else {
          defaults[f.name] = f.default ?? f.options?.[0] ?? '';
        }
      }
      setInputs(defaults);
      setResult(null);
      setBatchResult(null);
    } catch (e: any) {
      onError(e.message);
    }
  }

  async function submitPrediction(e: Event) {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await apiFetch<any>('/api/predict', {
        method: 'POST',
        body: JSON.stringify({ inputs, model_key: modelKey }),
      });
      setResult(res);
    } catch (err: any) {
      onError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleBatchFile(file: File) {
    if (!schema) return;
    setBusy(true);
    try {
      const form = new FormData();
      form.append('file', file);
      form.append('model_key', batchModelKey || schema.trained_models[0]?.key || 'knn');
      const res = await apiFetch<any>('/api/predict/batch', { method: 'POST', body: form });
      setBatchResult(res);
    } catch (err: any) {
      onError(err.message || 'Échec de la prédiction par lots.');
    } finally {
      setBusy(false);
    }
  }

  function downloadBatchCsv() {
    if (!batchResult) return;
    const blob = new Blob([batchResult.csv_text], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'predictions_datalab.csv';
    a.click();
    URL.revokeObjectURL(url);
  }

  if (!status?.split_locked || status.trained_model_keys.length === 0 || !schema) {
    return (
      <div class="glass-plate rounded-lg p-8 text-center text-sm text-[var(--ink-secondary)]">
        Entraînez d'abord au moins un modèle à l'étape 04 pour effectuer des prédictions sur de nouvelles données.
      </div>
    );
  }

  return (
    <div class="flex flex-col gap-6">
      <div class="flex flex-wrap items-end justify-between gap-4 border-b border-[var(--border-hairline)] pb-4">
        <div>
          <span class="font-mono-data text-[11px] uppercase tracking-[0.14em] text-[var(--accent)]">
            06 / PRÉDICTION UNITAIRE &amp; PAR LOTS
          </span>
          <h2 class="font-display text-2xl sm:text-3xl font-extrabold tracking-tight text-[var(--ink-primary)] mt-1">
            Prédire la classe « {schema.target_col} » sur de nouvelles données
          </h2>
          <p class="text-sm text-[var(--ink-secondary)] mt-1 max-w-3xl">
            Rejeu fidèle du pipeline appris sur Train (bornes IQR, encodage et normalisation) sur une observation saisie
            ou tout un fichier multi-format (.csv, .xlsx, .arff, .tsv, .txt, .data, .json, .zip).
          </p>
        </div>

        <div class="inline-flex rounded border border-[var(--border-hairline)] p-0.5 bg-[var(--bg-recessed)] font-mono-data text-xs">
          <button
            type="button"
            onClick={() => setMode('single')}
            class={`px-3.5 py-1.5 rounded cursor-pointer ${
              mode === 'single' ? 'bg-[var(--accent)] text-[var(--accent-ink)] font-semibold' : 'text-[var(--ink-secondary)]'
            }`}
          >
            Saisie Unitaire
          </button>
          <button
            type="button"
            onClick={() => setMode('batch')}
            class={`px-3.5 py-1.5 rounded cursor-pointer ${
              mode === 'batch' ? 'bg-[var(--accent)] text-[var(--accent-ink)] font-semibold' : 'text-[var(--ink-secondary)]'
            }`}
          >
            Prédiction par Lots (Fichier)
          </button>
        </div>
      </div>

      {mode === 'single' ? (
        <div class="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
          {/* Form */}
          <form onSubmit={submitPrediction} class="xl:col-span-5 glass-plate rounded-lg p-5 flex flex-col gap-4">
            <div class="flex items-center justify-between border-b border-[var(--border-hairline)] pb-2.5">
              <span class="font-mono-data text-xs font-semibold uppercase text-[var(--ink-primary)]">
                Attributs d'entrée ({schema.features.length})
              </span>
              <select
                value={modelKey}
                onChange={(e) => setModelKey((e.target as HTMLSelectElement).value)}
                class="dl-select !py-1 text-xs font-mono-data"
              >
                <option value="all">Comparer tous les modèles ({schema.trained_models.length})</option>
                {schema.trained_models.map((m) => (
                  <option key={m.key} value={m.key}>{m.name}</option>
                ))}
              </select>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 max-h-[460px] overflow-y-auto pr-1">
              {schema.features.map((f) => (
                <label key={f.name} class="flex flex-col gap-1 text-xs">
                  <span class="font-mono-data text-[var(--ink-secondary)] truncate" title={f.name}>
                    {f.name}
                  </span>
                  {f.kind === 'numeric' ? (
                    <input
                      type="number"
                      step={f.is_int ? '1' : 'any'}
                      value={inputs[f.name] ?? ''}
                      onInput={(e) =>
                        setInputs((prev) => ({ ...prev, [f.name]: (e.target as HTMLInputElement).value }))
                      }
                      class="dl-input font-mono-data tabular-nums text-xs"
                    />
                  ) : (
                    <select
                      value={inputs[f.name] ?? ''}
                      onChange={(e) =>
                        setInputs((prev) => ({ ...prev, [f.name]: (e.target as HTMLSelectElement).value }))
                      }
                      class="dl-select font-mono-data text-xs"
                    >
                      {(f.options || []).map((opt) => (
                        <option key={opt} value={opt}>{opt}</option>
                      ))}
                    </select>
                  )}
                  {f.kind === 'numeric' && (
                    <span class="font-mono-data text-[10px] text-[var(--ink-muted)] tabular-nums">
                      Train : [{f.min} ; {f.max}]
                    </span>
                  )}
                </label>
              ))}
            </div>

            <button type="submit" disabled={busy} class="dl-btn-primary w-full">
              {busy ? 'Calcul en cours...' : 'Lancer la prédiction'}
            </button>
          </form>

          {/* Results */}
          <div class="xl:col-span-7 flex flex-col gap-4">
            {!result && (
              <div class="glass-plate rounded-lg p-8 text-center text-sm text-[var(--ink-secondary)]">
                Renseignez les attributs à gauche puis cliquez sur « Lancer la prédiction ».
              </div>
            )}

            {result?.warnings && result.warnings.length > 0 && (
              <div class="recessed-plate rounded-md p-3 border-l-2 border-l-[var(--status-warn)] text-xs font-mono-data text-[var(--ink-primary)] space-y-1">
                {result.warnings.map((w, i) => (
                  <div key={i}>{w}</div>
                ))}
              </div>
            )}

            {result?.predictions.map((p) => (
              <div key={p.key} class="glass-plate rounded-lg p-5 flex flex-col gap-3">
                <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] pb-2.5">
                  <div>
                    <span class="font-mono-data text-[11px] text-[var(--ink-secondary)]">
                      {p.name} — Exactitude Test {(p.model_accuracy * 100).toFixed(1)}%
                    </span>
                    <div class="font-display text-2xl font-extrabold text-[var(--accent)] mt-0.5">
                      {p.predicted_class}
                    </div>
                  </div>
                  <span class="font-mono-data text-xs px-2.5 py-1 rounded bg-[var(--accent-soft)] border border-[var(--accent-border)] text-[var(--accent)]">
                    CLASSE PRÉDITE
                  </span>
                </div>

                {p.probabilities.length > 0 && (
                  <div class="flex flex-col gap-1.5">
                    {p.probabilities.map((pr) => (
                      <div key={pr.class} class="flex flex-col gap-0.5">
                        <div class="flex justify-between text-xs font-mono-data tabular-nums">
                          <span class={pr.class === p.predicted_class ? 'text-[var(--ink-primary)] font-semibold' : 'text-[var(--ink-secondary)]'}>
                            {pr.class}
                          </span>
                          <span>{(pr.probability * 100).toFixed(1)}%</span>
                        </div>
                        <div class="h-1.5 rounded bg-[var(--bg-recessed)] overflow-hidden">
                          <div
                            class="h-full"
                            style={{
                              width: `${Math.max(1, pr.probability * 100)}%`,
                              backgroundColor: pr.class === p.predicted_class ? 'var(--series-1)' : 'var(--border-strong)',
                            }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                {p.decision_path && p.decision_path.length > 0 && (
                  <div class="recessed-plate rounded p-3 flex flex-col gap-1.5 mt-1">
                    <span class="font-mono-data text-[10px] uppercase tracking-wider text-[var(--ink-secondary)]">
                      Chemin de décision parcouru dans l'arbre ({p.algorithm})
                    </span>
                    <div class="flex flex-wrap items-center gap-1.5 text-xs font-mono-data">
                      {p.decision_path.map((step, idx) =>
                        step.is_leaf ? (
                          <span key={idx} class="px-2 py-0.5 rounded bg-[var(--accent-soft)] text-[var(--accent)] border border-[var(--accent-border)]">
                            &rarr; Feuille : {step.predicted_class} (n={step.samples})
                          </span>
                        ) : (
                          <span key={idx} class="px-2 py-0.5 rounded bg-[var(--bg-elevated)] border border-[var(--border-hairline)] text-[var(--ink-primary)]">
                            {step.feature} ({step.value}) {step.operator} {step.threshold}
                          </span>
                        )
                      )}
                    </div>
                  </div>
                )}
              </div>
            ))}

            {result?.transformed_row && (
              <div class="glass-plate rounded-lg p-4 flex flex-col gap-2">
                <span class="font-mono-data text-[10px] uppercase tracking-wider text-[var(--ink-secondary)]">
                  Vecteur transformé injecté dans le modèle (après capping, encodage &amp; normalisation Train)
                </span>
                <div class="flex flex-wrap gap-2 font-mono-data text-[11px] tabular-nums">
                  {Object.entries(result.transformed_row).map(([k, v]) => (
                    <span key={k} class="recessed-plate px-2 py-1 rounded">
                      <span class="text-[var(--ink-muted)]">{k}:</span>{' '}
                      <span class="text-[var(--ink-primary)]">{v}</span>
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      ) : (
        <div class="flex flex-col gap-4">
          <div class="glass-plate rounded-lg p-5 flex flex-wrap items-center justify-between gap-4">
            <div class="flex flex-wrap items-center gap-3">
              <label class="font-mono-data text-xs text-[var(--ink-secondary)] flex items-center gap-2">
                Modèle :
                <select
                  value={batchModelKey}
                  onChange={(e) => setBatchModelKey((e.target as HTMLSelectElement).value)}
                  class="dl-select !py-1.5 text-xs"
                >
                  {schema.trained_models.map((m) => (
                    <option key={m.key} value={m.key}>{m.name}</option>
                  ))}
                </select>
              </label>
              <input
                ref={batchInputRef}
                type="file"
                accept=".csv,.xlsx,.xlsm,.arff,.txt,.data,.dat,.tsv,.tab,.json,.jsonl,.zip"
                class="hidden"
                onChange={(e) => {
                  const input = e.target as HTMLInputElement;
                  const f = input.files?.[0];
                  if (f) handleBatchFile(f);
                  input.value = '';
                }}
              />
              <button type="button" disabled={busy} onClick={() => batchInputRef.current?.click()} class="dl-btn-primary">
                {busy ? 'Traitement du lot...' : 'Importer un fichier à prédire'}
              </button>
            </div>

            {batchResult && (
              <button type="button" onClick={downloadBatchCsv} class="dl-btn-ghost">
                Télécharger le CSV enrichi ({batchResult.total_rows} lignes)
              </button>
            )}
          </div>

          {batchResult && (
            <div class="glass-plate rounded-lg p-5 flex flex-col gap-4">
              {batchResult.warnings && batchResult.warnings.length > 0 && (
                <div class="recessed-plate rounded-md p-3 border-l-2 border-l-[var(--status-warn)] text-xs font-mono-data text-[var(--ink-primary)] space-y-1">
                  {batchResult.warnings.map((w, i) => (
                    <div key={i}>{w}</div>
                  ))}
                </div>
              )}
              <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] pb-3">
                <div>
                  <span class="font-mono-data text-xs text-[var(--accent)]">
                    PRÉDICTION PAR LOTS TERMINÉE — {batchResult.model_name}
                  </span>
                  <h3 class="font-display text-lg font-bold text-[var(--ink-primary)]">
                    {batchResult.total_rows} observation(s) classifiée(s)
                  </h3>
                </div>
                <div class="flex flex-wrap gap-2 font-mono-data text-xs">
                  {batchResult.class_counts.map((c) => (
                    <span key={c.class} class="recessed-plate px-2.5 py-1 rounded">
                      {c.class} : <strong class="text-[var(--accent)]">{c.count}</strong>
                    </span>
                  ))}
                </div>
              </div>

              <div class="overflow-x-auto recessed-plate rounded max-h-[420px]">
                <table class="w-full text-left border-collapse text-xs font-mono-data tabular-nums">
                  <thead>
                    <tr class="border-b border-[var(--border-hairline)] text-[var(--ink-secondary)]">
                      {batchResult.columns.map((c) => (
                        <th key={c} class="p-2.5 whitespace-nowrap">{c}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {batchResult.preview.map((row, idx) => (
                      <tr key={idx} class="border-b border-[var(--border-hairline)]/50">
                        {batchResult.columns.map((col) => (
                          <td
                            key={col}
                            class={`p-2.5 whitespace-nowrap ${
                              col === 'prediction_datalab' ? 'text-[var(--accent)] font-semibold' : ''
                            }`}
                          >
                            {row[col] === null ? 'NaN' : String(row[col])}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
