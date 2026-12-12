import { useEffect, useState } from 'preact/hooks';
import { ConfusionMatrix } from '../charts/ConfusionMatrix';
import { RocCurveChart } from '../charts/RocCurveChart';
import { BarCompareChart } from '../charts/BarCompareChart';
import { DecisionTreeSvg } from '../charts/DecisionTreeSvg';
import { ProjectionViewport } from '../charts/ProjectionViewport';
import { getSessionId } from './api';
import type { TrainedModelSummary } from './types';

interface Props {
  models: Record<string, TrainedModelSummary>;
  comparison: { models: any[]; best_key: string | null } | null;
  onNext: () => void;
}

export function StepEvaluate({ models, comparison, onNext }: Props) {
  const keys = Object.keys(models);
  const [selectedKey, setSelectedKey] = useState<string>(keys[0] || '');

  useEffect(() => {
    if (keys.length > 0 && !models[selectedKey]) {
      setSelectedKey(keys[0]);
    }
  }, [keys.join(',')]);

  if (keys.length === 0) {
    return (
      <div class="glass-plate rounded-lg p-8 text-center text-sm text-[var(--ink-secondary)]">
        Aucun modèle entraîné pour le moment. Entraînez au moins un algorithme à l'étape 04.
      </div>
    );
  }

  const active = models[selectedKey] || models[keys[0]];
  const sid = encodeURIComponent(getSessionId());
  const overfitGap = active.metrics.overfit_gap ?? 0;

  return (
    <div class="flex flex-col gap-6">
      <div class="flex flex-wrap items-end justify-between gap-4 border-b border-[var(--border-hairline)] pb-4">
        <div>
          <span class="font-mono-data text-[11px] uppercase tracking-[0.14em] text-[var(--accent)]">
            05 / ÉVALUATION, PROJECTION 2D/3D &amp; ARÈNE COMPARATIVE
          </span>
          <h2 class="font-display text-2xl sm:text-3xl font-extrabold tracking-tight text-[var(--ink-primary)] mt-1">
            Métriques, frontières de décision &amp; courbes ROC
          </h2>
          <p class="text-sm text-[var(--ink-secondary)] mt-1">
            Comparez les scores Train vs Test (surapprentissage), explorez l'espace latent ACP en 2D/3D et exportez le compte-rendu.
          </p>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <a
            href={`/api/report/export?format=html&session_id=${sid}`}
            target="_blank"
            rel="noopener"
            class="dl-btn-ghost"
          >
            Compte-rendu (PDF / HTML)
          </a>
          <a
            href={`/api/report/export?format=json&session_id=${sid}`}
            download="datalab_rapport.json"
            class="dl-btn-ghost"
          >
            Export JSON
          </a>
          <button type="button" onClick={onNext} class="dl-btn-primary">
            Passer à 06 / Prédiction &rarr;
          </button>
        </div>
      </div>

      {/* Comparison arena */}
      {comparison && comparison.models.length > 0 && (
        <div class="grid grid-cols-1 xl:grid-cols-12 gap-4">
          <div class="xl:col-span-7">
            <BarCompareChart models={comparison.models} bestKey={comparison.best_key} />
          </div>
          <div class="xl:col-span-5 glass-plate rounded-lg p-5 flex flex-col gap-3">
            <h3 class="font-display text-base font-bold text-[var(--ink-primary)] border-b border-[var(--border-hairline)] pb-2.5">
              Tableau comparatif global (Train vs Test)
            </h3>
            <div class="overflow-x-auto">
              <table class="w-full text-left border-collapse text-xs font-mono-data tabular-nums">
                <thead>
                  <tr class="border-b border-[var(--border-hairline)] text-[var(--ink-muted)]">
                    <th class="py-2 pr-2">Modèle</th>
                    <th class="py-2 px-1.5">Train</th>
                    <th class="py-2 px-1.5">Test</th>
                    <th class="py-2 px-1.5">Écart</th>
                    <th class="py-2 px-1.5">F1</th>
                    <th class="py-2 pl-1.5">AUC</th>
                  </tr>
                </thead>
                <tbody>
                  {comparison.models.map((m) => {
                    const isBest = m.key === comparison.best_key;
                    const gap = m.overfit_gap ?? 0;
                    return (
                      <tr
                        key={m.key}
                        onClick={() => setSelectedKey(m.key)}
                        class={`border-b border-[var(--border-hairline)]/60 cursor-pointer transition-colors ${
                          selectedKey === m.key ? 'bg-[var(--accent-soft)]' : 'hover:bg-[var(--bg-recessed)]'
                        }`}
                      >
                        <td class={`py-2 pr-2 font-semibold ${isBest ? 'text-[var(--accent)]' : 'text-[var(--ink-primary)]'}`}>
                          {m.name}
                        </td>
                        <td class="py-2 px-1.5 text-[var(--ink-secondary)]">
                          {m.train_accuracy != null ? `${(m.train_accuracy * 100).toFixed(1)}%` : '—'}
                        </td>
                        <td class="py-2 px-1.5 font-semibold">{(m.accuracy * 100).toFixed(1)}%</td>
                        <td
                          class={`py-2 px-1.5 ${
                            gap > 0.12 ? 'text-[var(--status-warn)] font-semibold' : 'text-[var(--ink-muted)]'
                          }`}
                        >
                          {gap >= 0 ? `+${(gap * 100).toFixed(1)}%` : `${(gap * 100).toFixed(1)}%`}
                        </td>
                        <td class="py-2 px-1.5">{(m.f1 * 100).toFixed(1)}%</td>
                        <td class="py-2 pl-1.5">{m.roc_auc != null ? m.roc_auc.toFixed(3) : '—'}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* Individual model selector */}
      <div class="flex flex-wrap gap-2">
        {keys.map((k) => (
          <button
            key={k}
            type="button"
            onClick={() => setSelectedKey(k)}
            class={`px-3.5 py-2 rounded-md text-xs font-mono-data border transition-colors cursor-pointer ${
              active.key === k
                ? 'bg-[var(--accent)] text-[var(--accent-ink)] border-[var(--accent)] font-semibold'
                : 'glass-plate text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
            }`}
          >
            {models[k].name}
          </button>
        ))}
      </div>

      {/* KPIs for selected model */}
      <div class="grid grid-cols-2 sm:grid-cols-6 gap-3 font-mono-data tabular-nums">
        <div class="glass-plate rounded-lg p-4">
          <span class="text-[10px] text-[var(--ink-muted)] block">EXACTITUDE TEST</span>
          <span class="text-2xl font-bold text-[var(--accent)]">{(active.metrics.accuracy * 100).toFixed(1)}%</span>
        </div>
        <div class="glass-plate rounded-lg p-4">
          <span class="text-[10px] text-[var(--ink-muted)] block">EXACTITUDE TRAIN</span>
          <span class="text-2xl font-bold text-[var(--ink-primary)]">
            {active.metrics.train_accuracy != null ? `${(active.metrics.train_accuracy * 100).toFixed(1)}%` : '—'}
          </span>
          <span class={`text-[10px] block mt-0.5 ${overfitGap > 0.12 ? 'text-[var(--status-warn)]' : 'text-[var(--ink-muted)]'}`}>
            Écart : {overfitGap >= 0 ? `+${(overfitGap * 100).toFixed(1)}%` : `${(overfitGap * 100).toFixed(1)}%`}
          </span>
        </div>
        <div class="glass-plate rounded-lg p-4">
          <span class="text-[10px] text-[var(--ink-muted)] block">PRÉCISION</span>
          <span class="text-2xl font-bold text-[var(--ink-primary)]">{(active.metrics.precision * 100).toFixed(1)}%</span>
        </div>
        <div class="glass-plate rounded-lg p-4">
          <span class="text-[10px] text-[var(--ink-muted)] block">RAPPEL</span>
          <span class="text-2xl font-bold text-[var(--ink-primary)]">{(active.metrics.recall * 100).toFixed(1)}%</span>
        </div>
        <div class="glass-plate rounded-lg p-4">
          <span class="text-[10px] text-[var(--ink-muted)] block">F1-SCORE</span>
          <span class="text-2xl font-bold text-[var(--ink-primary)]">{(active.metrics.f1 * 100).toFixed(1)}%</span>
        </div>
        <div class="glass-plate rounded-lg p-4">
          <span class="text-[10px] text-[var(--ink-muted)] block">ROC AUC</span>
          <span class="text-2xl font-bold text-[var(--series-2)]">
            {active.metrics.roc_auc != null ? active.metrics.roc_auc.toFixed(3) : '—'}
          </span>
        </div>
      </div>

      {/* 2D Decision Boundaries & 3D PCA Latent Viewport */}
      <ProjectionViewport
        modelKey={active.key}
        modelName={active.name}
        revision={`${active.key}:${active.name}:${active.metrics.accuracy}:${JSON.stringify(active.params)}`}
      />

      {/* Confusion matrix & ROC curve */}
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <ConfusionMatrix
          title={`Matrice de confusion — ${active.name}`}
          labels={active.confusion_matrix.labels}
          raw={active.confusion_matrix.raw}
          normalized={active.confusion_matrix.normalized}
        />
        <RocCurveChart title={`Courbe ROC — ${active.name}`} roc={active.roc} />
      </div>

      {/* Per-class breakdown + feature importance */}
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div
          class={`glass-plate rounded-lg p-4 flex flex-col gap-3 ${
            !active.feature_importances || active.feature_importances.length === 0 ? 'lg:col-span-2' : ''
          }`}
        >
          <h4 class="font-display text-sm font-bold text-[var(--ink-primary)] border-b border-[var(--border-hairline)] pb-2">
            Rapport détaillé par classe
          </h4>
          <table class="w-full text-left border-collapse text-xs font-mono-data tabular-nums">
            <thead>
              <tr class="border-b border-[var(--border-hairline)] text-[var(--ink-muted)]">
                <th class="py-1.5">Classe</th>
                <th class="py-1.5">Précision</th>
                <th class="py-1.5">Rappel</th>
                <th class="py-1.5">F1-Score</th>
                <th class="py-1.5">Support</th>
              </tr>
            </thead>
            <tbody>
              {active.per_class.map((row) => (
                <tr key={row.class} class="border-b border-[var(--border-hairline)]/50">
                  <td class="py-1.5 font-semibold text-[var(--ink-primary)]">{row.class}</td>
                  <td class="py-1.5">{(row.precision * 100).toFixed(1)}%</td>
                  <td class="py-1.5">{(row.recall * 100).toFixed(1)}%</td>
                  <td class="py-1.5">{(row.f1 * 100).toFixed(1)}%</td>
                  <td class="py-1.5 text-[var(--ink-secondary)]">{row.support}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {active.feature_importances && active.feature_importances.length > 0 && (
          <div class="glass-plate rounded-lg p-4 flex flex-col gap-3">
            <h4 class="font-display text-sm font-bold text-[var(--ink-primary)] border-b border-[var(--border-hairline)] pb-2">
              Importance des attributs ({active.algorithm})
            </h4>
            <div class="flex flex-col gap-2">
              {active.feature_importances.slice(0, 8).map((fi) => (
                <div key={fi.feature} class="flex flex-col gap-1">
                  <div class="flex justify-between text-xs font-mono-data tabular-nums">
                    <span class="text-[var(--ink-primary)]">{fi.feature}</span>
                    <span class="text-[var(--ink-secondary)]">{(fi.importance * 100).toFixed(1)}%</span>
                  </div>
                  <div class="h-1.5 rounded bg-[var(--bg-recessed)] overflow-hidden">
                    <div class="h-full bg-[var(--series-1)]" style={{ width: `${Math.max(2, fi.importance * 100)}%` }} />
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {active.tree && (
        <DecisionTreeSvg tree={active.tree} title={`Structure de l'arbre — ${active.name}`} />
      )}
    </div>
  );
}
