import { useEffect, useState } from 'preact/hooks';
import { apiFetch } from './api';
import { HistogramChart } from '../charts/HistogramChart';
import { BoxplotChart } from '../charts/BoxplotChart';
import { CorrelationMatrix } from '../charts/CorrelationMatrix';
import type {
  BoxplotItem,
  CorrelationData,
  EdaDistributions,
  EdaOverview,
} from './types';

interface Props {
  overview: EdaOverview | null;
  onError: (msg: string) => void;
  onNext: () => void;
}

type ExploreTab = 'overview' | 'distributions' | 'correlation' | 'boxplots' | 'duplicates';

export function StepExplore({ overview, onError, onNext }: Props) {
  const [tab, setTab] = useState<ExploreTab>('overview');
  const [rowsData, setRowsData] = useState<{
    columns: string[];
    rows: Record<string, unknown>[];
    page: number;
    total_pages: number;
    total_rows: number;
  } | null>(null);
  const [dists, setDists] = useState<EdaDistributions | null>(null);
  const [corr, setCorr] = useState<CorrelationData | null>(null);
  const [boxplots, setBoxplots] = useState<BoxplotItem[] | null>(null);
  const [loading, setLoading] = useState(false);

  const overviewSig = overview
    ? `${overview.dataset_name}|${overview.shape[0]}x${overview.shape[1]}|${overview.total_missing}|${overview.duplicate_count}|${overview.columns
        .map((c) => `${c.name}:${c.dtype}`)
        .join(',')}`
    : '';

  useEffect(() => {
    if (!overview) return;
    setRowsData(null);
    setDists(null);
    setCorr(null);
    setBoxplots(null);
    loadPage(1);
    if (tab === 'distributions') loadDistributions();
    if (tab === 'correlation') loadCorrelation();
    if (tab === 'boxplots') loadBoxplots();
  }, [overviewSig]);

  useEffect(() => {
    if (!overview) return;
    if (tab === 'distributions' && !dists) loadDistributions();
    if (tab === 'correlation' && !corr) loadCorrelation();
    if (tab === 'boxplots' && !boxplots) loadBoxplots();
  }, [tab]);

  async function loadPage(page: number) {
    try {
      const res = await apiFetch<any>(`/api/eda/rows?page=${page}&page_size=15`);
      setRowsData(res);
    } catch (e: any) {
      onError(e.message);
    }
  }

  async function loadDistributions() {
    setLoading(true);
    try {
      const res = await apiFetch<EdaDistributions>('/api/eda/distributions');
      setDists(res);
    } catch (e: any) {
      onError(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function loadCorrelation() {
    setLoading(true);
    try {
      const res = await apiFetch<CorrelationData>('/api/eda/correlation');
      setCorr(res);
    } catch (e: any) {
      onError(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function loadBoxplots() {
    setLoading(true);
    try {
      const res = await apiFetch<{ boxplots: BoxplotItem[] }>('/api/eda/boxplots?source=current');
      setBoxplots(res.boxplots);
    } catch (e: any) {
      onError(e.message);
    } finally {
      setLoading(false);
    }
  }

  if (!overview) {
    return (
      <div class="glass-plate rounded-lg p-8 text-center text-sm text-[var(--ink-secondary)]">
        Importez d'abord un jeu de données à l'étape 01.
      </div>
    );
  }

  const tabs: { id: ExploreTab; label: string }[] = [
    { id: 'overview', label: 'Aperçu & Types' },
    { id: 'distributions', label: 'Histogrammes & Catégories' },
    { id: 'correlation', label: 'Corrélation' },
    { id: 'boxplots', label: 'Boxplots (Outliers)' },
    { id: 'duplicates', label: `Doublons (${overview.duplicate_count})` },
  ];

  return (
    <div class="flex flex-col gap-6">
      <div class="flex flex-wrap items-end justify-between gap-4 border-b border-[var(--border-hairline)] pb-4">
        <div>
          <span class="font-mono-data text-[11px] uppercase tracking-[0.14em] text-[var(--accent)]">
            02 / VISUALISATION EXPLORATOIRE (EDA)
          </span>
          <h2 class="font-display text-2xl sm:text-3xl font-extrabold tracking-tight text-[var(--ink-primary)] mt-1">
            Inspecter la structure et les anomalies
          </h2>
          <p class="text-sm text-[var(--ink-secondary)] mt-1">
            Dimensions, types, valeurs manquantes, doublons, distributions, matrice de corrélation et boîtes à moustaches.
          </p>
        </div>

        <button type="button" onClick={onNext} class="dl-btn-primary">
          Passer à 03 / Prétraitement &rarr;
        </button>
      </div>

      {/* Sub-navigation */}
      <div class="flex flex-wrap gap-2">
        {tabs.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            class={`px-3.5 py-2 rounded-md text-xs font-mono-data transition-colors cursor-pointer border ${
              tab === t.id
                ? 'bg-[var(--accent)] text-[var(--accent-ink)] border-[var(--accent)] font-semibold'
                : 'glass-plate text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === 'overview' && (
        <div class="flex flex-col gap-5">
          {/* KPI strip */}
          <div class="grid grid-cols-2 sm:grid-cols-5 gap-3 font-mono-data tabular-nums">
            <div class="glass-plate rounded-lg p-3.5">
              <span class="text-[10px] text-[var(--ink-muted)] block">LIGNES × COLONNES</span>
              <span class="text-xl font-bold text-[var(--ink-primary)]">
                {overview.shape[0]} × {overview.shape[1]}
              </span>
            </div>
            <div class="glass-plate rounded-lg p-3.5">
              <span class="text-[10px] text-[var(--ink-muted)] block">NUMÉRIQUES</span>
              <span class="text-xl font-bold text-[var(--series-2)]">
                {overview.columns.filter((c) => c.kind === 'numeric').length}
              </span>
            </div>
            <div class="glass-plate rounded-lg p-3.5">
              <span class="text-[10px] text-[var(--ink-muted)] block">CATÉGORIELLES</span>
              <span class="text-xl font-bold text-[var(--series-3)]">
                {overview.columns.filter((c) => c.kind === 'categorical').length}
              </span>
            </div>
            <div class="glass-plate rounded-lg p-3.5">
              <span class="text-[10px] text-[var(--ink-muted)] block">VALEURS MANQUANTES</span>
              <span class="text-xl font-bold text-[var(--ink-primary)]">{overview.total_missing}</span>
            </div>
            <div class="glass-plate rounded-lg p-3.5">
              <span class="text-[10px] text-[var(--ink-muted)] block">DOUBLONS</span>
              <span class="text-xl font-bold text-[var(--ink-primary)]">{overview.duplicate_count}</span>
            </div>
          </div>

          {/* Column schema table */}
          <div class="glass-plate rounded-lg p-4 flex flex-col gap-3">
            <h3 class="font-display text-base font-bold text-[var(--ink-primary)]">
              Schéma des attributs & valeurs manquantes
            </h3>
            <div class="overflow-x-auto">
              <table class="w-full text-left border-collapse text-xs font-mono-data tabular-nums">
                <thead>
                  <tr class="border-b border-[var(--border-hairline)] text-[var(--ink-muted)]">
                    <th class="py-2 pr-3">Attribut</th>
                    <th class="py-2 px-3">Catégorie</th>
                    <th class="py-2 px-3">Type Pandas</th>
                    <th class="py-2 px-3">Manquants</th>
                    <th class="py-2 px-3">Uniques</th>
                    <th class="py-2 px-3">Dominance</th>
                    <th class="py-2 pl-3">Aperçu / Alerte</th>
                  </tr>
                </thead>
                <tbody>
                  {overview.columns.map((c) => (
                    <tr key={c.name} class="border-b border-[var(--border-hairline)]/60 hover:bg-[var(--bg-recessed)]">
                      <td class="py-2 pr-3 font-semibold text-[var(--ink-primary)]">{c.name}</td>
                      <td class="py-2 px-3">
                        <span
                          class={`px-1.5 py-0.5 rounded text-[10px] border ${
                            c.kind === 'numeric'
                              ? 'border-[var(--series-2)] text-[var(--series-2)]'
                              : 'border-[var(--series-3)] text-[var(--series-3)]'
                          }`}
                        >
                          {c.kind === 'numeric' ? 'NUM' : 'CAT'}
                        </span>
                      </td>
                      <td class="py-2 px-3 text-[var(--ink-secondary)]">{c.dtype}</td>
                      <td class="py-2 px-3">
                        <span class={c.missing_count > 0 ? 'text-[var(--status-warn)] font-semibold' : 'text-[var(--ink-secondary)]'}>
                          {c.missing_count} ({c.missing_pct}%)
                        </span>
                      </td>
                      <td class="py-2 px-3 text-[var(--ink-secondary)]">{c.unique_count}</td>
                      <td class="py-2 px-3 text-[var(--ink-secondary)]">{c.top_freq_pct}%</td>
                      <td class="py-2 pl-3 text-[var(--ink-secondary)]">
                        {c.numeric_in_text ? (
                          <span class="text-[var(--status-warn)]">Nombre stocké en texte</span>
                        ) : c.is_id_like ? (
                          <span class="text-[var(--status-info)]">Colonne index / ID</span>
                        ) : (
                          <span class="truncate block max-w-xs">{c.sample_values.join(', ')}</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* 5 first rows + paginated table */}
          <div class="glass-plate rounded-lg p-4 flex flex-col gap-3">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <h3 class="font-display text-base font-bold text-[var(--ink-primary)]">
                5 premières lignes & explorateur tabulaire
              </h3>
              {rowsData && (
                <div class="flex items-center gap-2 font-mono-data text-xs">
                  <button
                    type="button"
                    disabled={rowsData.page <= 1}
                    onClick={() => loadPage(rowsData.page - 1)}
                    class="dl-btn-ghost !py-1 !px-2.5"
                  >
                    Préc.
                  </button>
                  <span class="text-[var(--ink-secondary)] tabular-nums">
                    Page {rowsData.page} / {rowsData.total_pages} ({rowsData.total_rows} lignes)
                  </span>
                  <button
                    type="button"
                    disabled={rowsData.page >= rowsData.total_pages}
                    onClick={() => loadPage(rowsData.page + 1)}
                    class="dl-btn-ghost !py-1 !px-2.5"
                  >
                    Suiv.
                  </button>
                </div>
              )}
            </div>

            {rowsData && (
              <div class="overflow-x-auto recessed-plate rounded">
                <table class="w-full text-left border-collapse text-xs font-mono-data tabular-nums">
                  <thead>
                    <tr class="border-b border-[var(--border-hairline)] text-[var(--ink-secondary)]">
                      {rowsData.columns.map((col) => (
                        <th key={col} class="p-2.5 whitespace-nowrap font-medium">
                          {col}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {rowsData.rows.map((row, idx) => (
                      <tr key={idx} class="border-b border-[var(--border-hairline)]/50 hover:bg-[var(--bg-elevated)]/40">
                        {rowsData.columns.map((col) => {
                          const v = row[col];
                          return (
                            <td key={col} class="p-2.5 whitespace-nowrap">
                              {v === null || v === undefined ? (
                                <span class="text-[var(--status-warn)] italic">NaN</span>
                              ) : (
                                String(v)
                              )}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {tab === 'distributions' && (
        <div class="flex flex-col gap-6">
          {loading && <div class="text-xs font-mono-data text-[var(--ink-secondary)]">Calcul des distributions...</div>}

          {dists && dists.numeric.length > 0 && (
            <div class="flex flex-col gap-3">
              <h3 class="font-display text-base font-bold text-[var(--ink-primary)]">
                Variables numériques — Histogrammes & résumé des 5 nombres
              </h3>
              <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
                {dists.numeric.map((num) => (
                  <HistogramChart key={num.column} summary={num} />
                ))}
              </div>
            </div>
          )}

          {dists && dists.categorical.length > 0 && (
            <div class="flex flex-col gap-3">
              <h3 class="font-display text-base font-bold text-[var(--ink-primary)]">
                Variables catégorielles — Fréquences & fautes de casse/saisie
              </h3>
              <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                {dists.categorical.map((cat) => (
                  <div key={cat.column} class="glass-plate rounded-lg p-4 flex flex-col gap-3">
                    <div class="flex items-center justify-between gap-2 border-b border-[var(--border-hairline)] pb-2">
                      <span class="font-mono-data text-xs font-bold text-[var(--ink-primary)]">{cat.column}</span>
                      <span class="font-mono-data text-[11px] text-[var(--ink-secondary)]">
                        {cat.unique_count} modalité(s) | {cat.missing_count} NaN
                      </span>
                    </div>

                    {cat.case_anomalies.length > 0 && (
                      <div class="recessed-plate rounded p-2.5 border-l-2 border-l-[var(--status-warn)] text-xs">
                        <span class="font-mono-data text-[10px] uppercase text-[var(--status-warn)] font-semibold block">
                          Anomalie de casse / espaces détectée
                        </span>
                        {cat.case_anomalies.map((a, i) => (
                          <div key={i} class="font-mono-data text-[var(--ink-primary)] mt-0.5">
                            Variantes : {a.variants.join(' / ')} &rarr; {a.normalized}
                          </div>
                        ))}
                      </div>
                    )}

                    <div class="flex flex-col gap-2">
                      {cat.values.map((v) => (
                        <div key={v.label} class="flex flex-col gap-1">
                          <div class="flex justify-between text-xs font-mono-data tabular-nums">
                            <span class="text-[var(--ink-primary)] truncate">{v.label}</span>
                            <span class="text-[var(--ink-secondary)]">
                              {v.count} ({v.pct}%)
                            </span>
                          </div>
                          <div class="h-1.5 w-full rounded bg-[var(--bg-recessed)] overflow-hidden">
                            <div
                              class="h-full bg-[var(--series-3)]"
                              style={{ width: `${Math.max(2, v.pct)}%` }}
                            />
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {tab === 'correlation' && (
        <div>
          {loading && <div class="text-xs font-mono-data text-[var(--ink-secondary)]">Calcul de la matrice...</div>}
          {corr && <CorrelationMatrix data={corr} />}
        </div>
      )}

      {tab === 'boxplots' && (
        <div class="flex flex-col gap-4">
          {loading && <div class="text-xs font-mono-data text-[var(--ink-secondary)]">Calcul des boîtes à moustaches IQR...</div>}
          {boxplots && boxplots.length === 0 && (
            <div class="glass-plate rounded-lg p-6 text-sm text-[var(--ink-secondary)]">
              Aucune variable numérique disponible pour les boxplots.
            </div>
          )}
          {boxplots && boxplots.length > 0 && (
            <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
              {boxplots.map((b) => (
                <BoxplotChart key={b.column} item={b} />
              ))}
            </div>
          )}
        </div>
      )}

      {tab === 'duplicates' && (
        <div class="glass-plate rounded-lg p-5 flex flex-col gap-4">
          <div class="flex items-center justify-between">
            <h3 class="font-display text-base font-bold text-[var(--ink-primary)]">
              Inspection des lignes dupliquées ({overview.duplicate_count})
            </h3>
          </div>
          {overview.duplicate_count === 0 ? (
            <p class="text-sm text-[var(--ink-secondary)]">
              Aucun doublon exact détecté actuellement. (Astuce TP1 : si une colonne d'index type <code>Unnamed: 0</code> est présente, supprimez-la d'abord à l'étape 03 pour révéler les vrais doublons.)
            </p>
          ) : (
            <div class="overflow-x-auto recessed-plate rounded">
              <table class="w-full text-left border-collapse text-xs font-mono-data tabular-nums">
                <thead>
                  <tr class="border-b border-[var(--border-hairline)] text-[var(--ink-secondary)]">
                    {Object.keys(overview.duplicate_preview[0] || {}).map((k) => (
                      <th key={k} class="p-2 whitespace-nowrap">{k}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {overview.duplicate_preview.map((row, i) => (
                    <tr key={i} class="border-b border-[var(--border-hairline)]/50">
                      {Object.keys(row).map((k) => (
                        <td key={k} class="p-2 whitespace-nowrap">{row[k] === null ? 'NaN' : String(row[k])}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
