import { useEffect, useState } from 'preact/hooks';
import { apiFetch, getSessionId } from './api';
import { BoxplotChart } from '../charts/BoxplotChart';
import type { BoxplotItem, EdaOverview, PipelineStatus } from './types';

interface Props {
  overview: EdaOverview | null;
  status: PipelineStatus | null;
  onUpdate: (overview: EdaOverview | null, status: PipelineStatus, msg: string) => void;
  onError: (msg: string) => void;
  onNext: () => void;
}

export function StepPreprocess({ overview, status, onUpdate, onError, onNext }: Props) {
  const [busy, setBusy] = useState(false);

  // Pre-split controls
  const [typeCol, setTypeCol] = useState('');
  const [targetType, setTargetType] = useState('int');
  const [selectedDropCols, setSelectedDropCols] = useState<string[]>([]);
  const [typoCol, setTypoCol] = useState('');
  const [typoFrom, setTypoFrom] = useState('');
  const [typoTo, setTypoTo] = useState('');

  // Split controls
  const [targetCol, setTargetCol] = useState('');
  const [testPct, setTestPct] = useState(20);
  const [stratify, setStratify] = useState(true);
  const [randomState, setRandomState] = useState(42);

  // Post-split controls
  const [numStrategy, setNumStrategy] = useState<'median' | 'mean' | 'drop'>('median');
  const [catStrategy, setCatStrategy] = useState<'mode' | 'drop'>('mode');
  const [outlierMethod, setOutlierMethod] = useState<'iqr_clip' | 'keep' | 'drop'>('iqr_clip');
  const [outlierCols, setOutlierCols] = useState<string[]>([]);
  const [outlierComparison, setOutlierComparison] = useState<{ before: BoxplotItem[]; after: BoxplotItem[] } | null>(null);
  const [encodingMode, setEncodingMode] = useState<'auto' | 'binary_yes_no' | 'label' | 'onehot'>('auto');
  const [colEncodings, setColEncodings] = useState<Record<string, string>>({});
  const [normMethod, setNormMethod] = useState<'zscore' | 'minmax'>('zscore');
  const [macroNorm, setMacroNorm] = useState<'zscore' | 'minmax'>('zscore');

  const colSignature = overview ? overview.columns.map((c) => c.name).join(',') : '';

  useEffect(() => {
    if (!overview) return;
    const cols = overview.columns.map((c) => c.name);
    setSelectedDropCols((prev) => prev.filter((c) => cols.includes(c)));
    if (!typeCol || !cols.includes(typeCol)) {
      const trapNum = overview.columns.find((c) => c.numeric_in_text);
      setTypeCol(trapNum?.name || cols[0] || '');
    }
    if (!targetCol || !cols.includes(targetCol)) {
      const rec = overview.load_meta?.recommended_target;
      if (rec && cols.includes(rec)) {
        setTargetCol(rec);
      } else {
        const lastCat = [...overview.columns].reverse().find((c) => c.kind === 'categorical' || c.unique_count <= 10);
        setTargetCol(lastCat?.name || cols[cols.length - 1] || '');
      }
    }
  }, [overview?.dataset_name, colSignature]);

  useEffect(() => {
    if (status?.numeric_non_encoded_cols) {
      setOutlierCols(status.numeric_non_encoded_cols);
    }
  }, [status?.split_locked, status?.numeric_non_encoded_cols.join(',')]);

  async function runAction(url: string, body: unknown, hasCompare = false) {
    setBusy(true);
    try {
      const res = await apiFetch<any>(url, {
        method: 'POST',
        body: JSON.stringify(body),
      });
      if (hasCompare && res.before_boxplots && res.after_boxplots) {
        setOutlierComparison({ before: res.before_boxplots, after: res.after_boxplots });
      }
      const warnSuffix = res.warnings?.length ? ` (${res.warnings.join(' ')})` : '';
      onUpdate(res.overview ?? overview, res.status, `${res.message}${warnSuffix}`);
    } catch (e: any) {
      onError(e.message);
    } finally {
      setBusy(false);
    }
  }

  if (!overview || !status) {
    return (
      <div class="glass-plate rounded-lg p-8 text-center text-sm text-[var(--ink-secondary)]">
        Importez d'abord un jeu de données à l'étape 01.
      </div>
    );
  }

  const allCols = overview.columns.map((c) => c.name);
  const splitLocked = status.split_locked;
  const sid = encodeURIComponent(getSessionId());

  return (
    <div class="flex flex-col gap-6">
      <div class="flex flex-wrap items-end justify-between gap-4 border-b border-[var(--border-hairline)] pb-4">
        <div>
          <span class="font-mono-data text-[11px] uppercase tracking-[0.14em] text-[var(--accent)]">
            03 / PRÉTRAITEMENT GUIDÉ (TP1 + BOUCLIER ANTI-DATA-LEAKAGE)
          </span>
          <h2 class="font-display text-2xl sm:text-3xl font-extrabold tracking-tight text-[var(--ink-primary)] mt-1">
            Nettoyer, séparer et transformer sans fuite
          </h2>
          <p class="text-sm text-[var(--ink-secondary)] mt-1 max-w-3xl">
            Les opérations structurelles précèdent la séparation Train/Test. Toute statistique apprise (imputation,
            bornes IQR, encodage, normalisation) est calculée <strong>uniquement sur Train</strong> puis appliquée au Test.
          </p>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={!status.can_undo || busy}
            onClick={() => runAction('/api/preprocess/undo', {})}
            class="dl-btn-ghost"
          >
            Annuler
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => {
              setOutlierComparison(null);
              runAction('/api/preprocess/reset', {});
            }}
            class="dl-btn-ghost"
          >
            Réinitialiser
          </button>
          <a href={`/api/preprocess/export?session_id=${sid}`} class="dl-btn-ghost inline-block">
            Exporter CSV
          </a>
          {status.ready_for_models && (
            <button type="button" onClick={onNext} class="dl-btn-primary">
              Passer à 04 / Classification &rarr;
            </button>
          )}
        </div>
      </div>

      {/* MACRO RAPIDE TP1 (1 CLIC) */}
      {!splitLocked && (
        <div class="glass-plate rounded-lg p-4 flex flex-wrap items-center justify-between gap-4 border-l-2 border-l-[var(--series-2)]">
          <div class="max-w-xl">
            <span class="font-mono-data text-[10px] uppercase tracking-wider text-[var(--series-2)] font-semibold">
              EXÉCUTION RAPIDE / MACRO TP1 COMPLÈTE (ZÉRO FUITE)
            </span>
            <p class="text-xs text-[var(--ink-secondary)] mt-0.5">
              Enchaîne automatiquement : typage numérique, suppression ID/colinéaires/doublons, casse catégorielle,
              split {100 - testPct}/{testPct} sur <strong>{targetCol}</strong>, imputation, IQR clipping et normalisation.
            </p>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <select
              value={macroNorm}
              onChange={(e) => setMacroNorm((e.target as HTMLSelectElement).value as any)}
              class="dl-select !py-1.5 text-xs font-mono-data"
            >
              <option value="zscore">Z-Score</option>
              <option value="minmax">Min-Max</option>
            </select>
            <button
              type="button"
              disabled={busy || !targetCol}
              onClick={() =>
                runAction('/api/preprocess/quick-macro', {
                  target_col: targetCol,
                  test_size: testPct / 100,
                  norm_method: macroNorm,
                  stratify,
                  random_state: Number.isFinite(randomState) ? randomState : 42,
                })
              }
              class="dl-btn-primary"
            >
              Exécuter Macro TP1 (1 clic)
            </button>
          </div>
        </div>
      )}

      {/* PHASE A — PRE-SPLIT */}
      <section class={`glass-plate rounded-lg p-5 flex flex-col gap-4 ${splitLocked ? 'opacity-70' : ''}`}>
        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] pb-3">
          <div>
            <span class="font-mono-data text-[11px] uppercase tracking-wider text-[var(--series-2)]">
              PHASE A — NETTOYAGE STRUCTUREL PRÉ-SPLIT (ZÉRO FUITE)
            </span>
            <h3 class="font-display text-lg font-bold text-[var(--ink-primary)]">
              Types, attributs non significatifs, doublons & casse catégorielle
            </h3>
          </div>
          <span class="font-mono-data text-xs px-2.5 py-1 rounded border border-[var(--border-hairline)] bg-[var(--bg-recessed)]">
            {splitLocked ? 'VERROUILLÉ APRÈS SPLIT' : 'ACTIF'}
          </span>
        </div>

        <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {/* 1. Types */}
          <div class="recessed-plate rounded-md p-4 flex flex-col gap-3">
            <div class="flex items-center justify-between">
              <h4 class="font-mono-data text-xs font-semibold uppercase text-[var(--ink-primary)]">
                1. Traitement des types & allocation mémoire
              </h4>
              <button
                type="button"
                disabled={splitLocked || busy}
                onClick={() => runAction('/api/preprocess/types', { target_type: 'downcast_all' })}
                class="dl-btn-ghost !py-1 !px-2.5 !text-[11px]"
              >
                Optimiser mémoire
              </button>
            </div>
            <div class="flex flex-wrap items-center gap-2">
              <select
                value={typeCol}
                disabled={splitLocked}
                onChange={(e) => setTypeCol((e.target as HTMLSelectElement).value)}
                class="dl-select flex-1 min-w-[140px]"
              >
                {allCols.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
              <select
                value={targetType}
                disabled={splitLocked}
                onChange={(e) => setTargetType((e.target as HTMLSelectElement).value)}
                class="dl-select"
              >
                <option value="int">Entier (int)</option>
                <option value="float">Décimal (float)</option>
                <option value="str">Catégorie / Texte</option>
              </select>
              <button
                type="button"
                disabled={splitLocked || busy || !typeCol}
                onClick={() =>
                  runAction('/api/preprocess/types', {
                    column: typeCol,
                    target_type: targetType,
                    strip_quotes: true,
                    decimal_comma: true,
                  })
                }
                class="dl-btn-primary !py-2"
              >
                Convertir
              </button>
            </div>
            <p class="text-[11px] text-[var(--ink-secondary)]">
              Nettoie automatiquement les guillemets (ex: <code>"7420"</code>) et virgules décimales avant conversion.
            </p>
          </div>

          {/* 2. Doublons & Standardisation */}
          <div class="recessed-plate rounded-md p-4 flex flex-col gap-3">
            <h4 class="font-mono-data text-xs font-semibold uppercase text-[var(--ink-primary)]">
              2. Doublons ({overview.duplicate_count}) & Standardisation catégorielle
            </h4>
            <div class="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={splitLocked || busy}
                onClick={() => runAction('/api/preprocess/duplicates', {})}
                class="dl-btn-ghost"
              >
                Supprimer doublons ({overview.duplicate_count})
              </button>
              <button
                type="button"
                disabled={splitLocked || busy}
                onClick={() => runAction('/api/preprocess/standardize-cat', { strip: true, lower: true })}
                class="dl-btn-primary"
              >
                Standardiser casse & espaces
              </button>
            </div>

            {status.pre_split_categorical.length > 0 && (
              <div class="flex flex-wrap items-center gap-2 pt-2 border-t border-[var(--border-hairline)]">
                <select
                  value={typoCol || status.pre_split_categorical[0]}
                  disabled={splitLocked}
                  onChange={(e) => setTypoCol((e.target as HTMLSelectElement).value)}
                  class="dl-select text-xs"
                >
                  {status.pre_split_categorical.map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
                <input
                  type="text"
                  placeholder="Faute (ex: furnshed)"
                  value={typoFrom}
                  disabled={splitLocked}
                  onInput={(e) => setTypoFrom((e.target as HTMLInputElement).value)}
                  class="dl-input text-xs w-36"
                />
                <input
                  type="text"
                  placeholder="Correction (ex: furnished)"
                  value={typoTo}
                  disabled={splitLocked}
                  onInput={(e) => setTypoTo((e.target as HTMLInputElement).value)}
                  class="dl-input text-xs w-36"
                />
                <button
                  type="button"
                  disabled={splitLocked || busy || !typoFrom || !typoTo}
                  onClick={() => {
                    const col = typoCol || status.pre_split_categorical[0];
                    runAction('/api/preprocess/standardize-cat', {
                      columns: [col],
                      strip: false,
                      lower: false,
                      replacements: { [col]: { [typoFrom]: typoTo } },
                    });
                    setTypoFrom('');
                    setTypoTo('');
                  }}
                  class="dl-btn-ghost !py-1.5 !text-[11px]"
                >
                  Corriger
                </button>
              </div>
            )}
          </div>
        </div>

        {/* 3. Drop non-significant columns */}
        <div class="recessed-plate rounded-md p-4 flex flex-col gap-3">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <h4 class="font-mono-data text-xs font-semibold uppercase text-[var(--ink-primary)]">
              3. Suppression des attributs non significatifs / redondants
            </h4>
            <div class="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={splitLocked || busy}
                onClick={() => runAction('/api/preprocess/drop-columns', { mode: 'quasi_empty', threshold: 0.5 })}
                class="dl-btn-ghost !py-1 !px-2.5 !text-[11px]"
              >
                Auto quasi-vides (&ge;50% NaN)
              </button>
              <button
                type="button"
                disabled={splitLocked || busy}
                onClick={() => runAction('/api/preprocess/drop-columns', { mode: 'quasi_constant', threshold: 0.95 })}
                class="dl-btn-ghost !py-1 !px-2.5 !text-[11px]"
              >
                Auto quasi-constants (&ge;95%)
              </button>
              <button
                type="button"
                disabled={splitLocked || busy}
                onClick={() => runAction('/api/preprocess/drop-columns', { mode: 'high_corr', threshold: 0.9 })}
                class="dl-btn-ghost !py-1 !px-2.5 !text-[11px]"
              >
                Auto corrélés (|r|&ge;0.90)
              </button>
            </div>
          </div>

          <div class="flex flex-wrap gap-1.5">
            {allCols.map((c) => {
              const checked = selectedDropCols.includes(c);
              return (
                <button
                  key={c}
                  type="button"
                  disabled={splitLocked}
                  onClick={() =>
                    setSelectedDropCols((prev) => (prev.includes(c) ? prev.filter((x) => x !== c) : [...prev, c]))
                  }
                  class={`px-2.5 py-1 rounded text-xs font-mono-data border transition-colors cursor-pointer ${
                    checked
                      ? 'border-[var(--status-err)] bg-[var(--status-err)]/15 text-[var(--status-err)] font-semibold'
                      : 'border-[var(--border-hairline)] bg-[var(--bg-elevated)] text-[var(--ink-secondary)]'
                  }`}
                >
                  {checked ? `× ${c}` : c}
                </button>
              );
            })}
          </div>

          {selectedDropCols.length > 0 && (
            <div>
              <button
                type="button"
                disabled={splitLocked || busy}
                onClick={() => {
                  runAction('/api/preprocess/drop-columns', { mode: 'manual', columns: selectedDropCols });
                  setSelectedDropCols([]);
                }}
                class="dl-btn-primary !bg-[var(--status-err)] !text-white"
              >
                Supprimer {selectedDropCols.length} colonne(s) sélectionnée(s)
              </button>
            </div>
          )}
        </div>
      </section>

      {/* PHASE B — SPLIT */}
      <section class="glass-plate rounded-lg p-5 flex flex-col gap-4 border-l-2 border-l-[var(--accent)]">
        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] pb-3">
          <div>
            <span class="font-mono-data text-[11px] uppercase tracking-wider text-[var(--accent)]">
              PHASE B — CIBLE & SÉPARATION TRAIN / TEST (FRONTIÈRE ANTI-FUITE)
            </span>
            <h3 class="font-display text-lg font-bold text-[var(--ink-primary)]">
              Train ({100 - testPct}%) / Test ({testPct}%) — Choix utilisateur (recommandé 70%–80% / 30%–20%)
            </h3>
          </div>
          {splitLocked && (
            <span class="font-mono-data text-xs px-2.5 py-1 rounded bg-[var(--accent-soft)] border border-[var(--accent-border)] text-[var(--accent)]">
              TRAIN {status.train_shape?.[0]} | TEST {status.test_shape?.[0]} | CIBLE: {status.target_col}
            </span>
          )}
        </div>

        <div class="grid grid-cols-1 md:grid-cols-4 gap-4 items-end">
          <label class="flex flex-col gap-1.5 text-xs font-mono-data">
            <span class="text-[var(--ink-secondary)]">Variable cible (y)</span>
            <select
              value={targetCol}
              disabled={splitLocked}
              onChange={(e) => setTargetCol((e.target as HTMLSelectElement).value)}
              class="dl-select"
            >
              {allCols.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </label>

          <label class="flex flex-col gap-1.5 text-xs font-mono-data">
            <div class="flex justify-between text-[var(--ink-secondary)]">
              <span>Ratio Train / Test</span>
              <span class="text-[var(--ink-primary)] font-semibold tabular-nums">
                {100 - testPct}% / {testPct}%
              </span>
            </div>
            <input
              type="range"
              min="15"
              max="35"
              step="5"
              value={testPct}
              disabled={splitLocked}
              onInput={(e) => setTestPct(Number((e.target as HTMLInputElement).value))}
              class="dl-range my-2"
            />
            <div class="flex gap-2">
              {[20, 25, 30].map((v) => (
                <button
                  key={v}
                  type="button"
                  disabled={splitLocked}
                  onClick={() => setTestPct(v)}
                  class={`px-2 py-0.5 rounded text-[10px] border cursor-pointer ${
                    testPct === v
                      ? 'border-[var(--accent)] text-[var(--accent)]'
                      : 'border-[var(--border-hairline)] text-[var(--ink-muted)]'
                  }`}
                >
                  {100 - v}/{v}
                </button>
              ))}
            </div>
          </label>

          <div class="flex flex-col gap-2 text-xs font-mono-data">
            <label class="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={stratify}
                disabled={splitLocked}
                onChange={(e) => setStratify((e.target as HTMLInputElement).checked)}
              />
              <span>Stratification (conserver proportions)</span>
            </label>
            <label class="flex items-center gap-2">
              <span class="text-[var(--ink-secondary)]">Seed :</span>
              <input
                type="number"
                value={randomState}
                disabled={splitLocked}
                onInput={(e) => {
                  const val = Number((e.target as HTMLInputElement).value);
                  setRandomState(Number.isFinite(val) ? val : 42);
                }}
                class="dl-input !py-1 w-20 text-xs"
              />
            </label>
          </div>

          <div>
            <button
              type="button"
              disabled={splitLocked || busy || !targetCol}
              onClick={() =>
                runAction('/api/preprocess/split', {
                  target_col: targetCol,
                  test_size: testPct / 100,
                  stratify,
                  random_state: randomState,
                })
              }
              class="dl-btn-primary w-full"
            >
              {splitLocked ? 'Séparation verrouillée' : 'Verrouiller la séparation'}
            </button>
          </div>
        </div>
      </section>

      {/* PHASE C — POST-SPLIT */}
      <section class={`glass-plate rounded-lg p-5 flex flex-col gap-5 ${!splitLocked ? 'opacity-50 pointer-events-none' : ''}`}>
        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] pb-3">
          <div>
            <span class="font-mono-data text-[11px] uppercase tracking-wider text-[var(--accent)]">
              PHASE C — TRANSFORMATIONS APPRISES SUR TRAIN UNIQUEMENT
            </span>
            <h3 class="font-display text-lg font-bold text-[var(--ink-primary)]">
              Ordre strict : Imputation &rarr; Outliers &rarr; Encodage &rarr; Normalisation (numériques non encodées)
            </h3>
          </div>
          {!splitLocked && (
            <span class="font-mono-data text-xs text-[var(--status-warn)]">
              Verrouillez d'abord la Phase B pour débloquer
            </span>
          )}
        </div>

        {/* C1. Missing values + C3. Encoding */}
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div class="recessed-plate rounded-md p-4 flex flex-col gap-3">
            <div class="flex items-center justify-between">
              <h4 class="font-mono-data text-xs font-semibold uppercase text-[var(--ink-primary)]">
                1. Valeurs manquantes (fit Train)
              </h4>
              <span class="font-mono-data text-[11px] text-[var(--ink-secondary)] tabular-nums">
                NaN Train: {status.train_nan} | Test: {status.test_nan}
              </span>
            </div>
            <div class="grid grid-cols-2 gap-2 text-xs font-mono-data">
              <label class="flex flex-col gap-1">
                <span class="text-[var(--ink-secondary)]">Numériques</span>
                <select
                  value={numStrategy}
                  onChange={(e) => setNumStrategy((e.target as HTMLSelectElement).value as any)}
                  class="dl-select text-xs"
                >
                  <option value="median">Médiane (recommandé si outliers)</option>
                  <option value="mean">Moyenne</option>
                  <option value="drop">Supprimer lignes NaN</option>
                </select>
              </label>
              <label class="flex flex-col gap-1">
                <span class="text-[var(--ink-secondary)]">Catégorielles</span>
                <select
                  value={catStrategy}
                  onChange={(e) => setCatStrategy((e.target as HTMLSelectElement).value as any)}
                  class="dl-select text-xs"
                >
                  <option value="mode">Mode (valeur la plus fréquente)</option>
                  <option value="drop">Supprimer lignes NaN</option>
                </select>
              </label>
            </div>
            <button
              type="button"
              disabled={busy}
              onClick={() => runAction('/api/preprocess/missing', { num_strategy: numStrategy, cat_strategy: catStrategy })}
              class="dl-btn-primary self-start"
            >
              Appliquer l'imputation
            </button>
          </div>

          <div class="recessed-plate rounded-md p-4 flex flex-col gap-3">
            <div class="flex items-center justify-between">
              <h4 class="font-mono-data text-xs font-semibold uppercase text-[var(--ink-primary)]">
                3. Encodage catégoriel (fit Train)
              </h4>
              <span class="font-mono-data text-[11px] text-[var(--ink-secondary)]">
                Restantes : {status.post_split_categorical.length}
              </span>
            </div>
            {status.post_split_categorical.length === 0 ? (
              <p class="text-xs text-[var(--status-ok)] font-mono-data">
                Toutes les variables explicatives sont désormais numériques ({status.encoded_cols.length} colonne(s) encodée(s)).
              </p>
            ) : (
              <>
                <div class="flex flex-wrap items-center gap-2 text-xs font-mono-data">
                  <select
                    value={encodingMode}
                    onChange={(e) => setEncodingMode((e.target as HTMLSelectElement).value as any)}
                    class="dl-select text-xs flex-1"
                  >
                    <option value="auto">Auto (yes/no &rarr; 1/0, binaire &rarr; Label, &gt;2 &rarr; One-Hot)</option>
                    <option value="label">Label Encoding (catégories ordonnées)</option>
                    <option value="onehot">One-Hot Encoding (catégories sans ordre)</option>
                    <option value="binary_yes_no">Binaire Yes/No (1/0)</option>
                  </select>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() =>
                      runAction('/api/preprocess/encode', {
                        default_strategy: encodingMode,
                        strategy_by_col: colEncodings,
                      })
                    }
                    class="dl-btn-primary"
                  >
                    Encoder tout
                  </button>
                </div>
                <div class="flex flex-wrap gap-2 max-h-24 overflow-y-auto pt-1">
                  {status.post_split_categorical.map((col) => (
                    <div key={col} class="flex items-center gap-1.5 text-[11px] font-mono-data bg-[var(--bg-elevated)] px-2 py-1 rounded border border-[var(--border-hairline)]">
                      <span>{col}</span>
                      <select
                        value={colEncodings[col] || encodingMode}
                        onChange={(e) =>
                          setColEncodings((prev) => ({ ...prev, [col]: (e.target as HTMLSelectElement).value }))
                        }
                        class="bg-transparent text-[var(--accent)] focus:outline-none"
                      >
                        <option value="auto">auto</option>
                        <option value="binary_yes_no">0/1</option>
                        <option value="label">label</option>
                        <option value="onehot">onehot</option>
                      </select>
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>
        </div>

        {/* C2. Outliers (BEFORE normalization) */}
        <div class="recessed-plate rounded-md p-4 flex flex-col gap-3">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h4 class="font-mono-data text-xs font-semibold uppercase text-[var(--ink-primary)]">
                2. Traitement des Outliers (AVANT normalisation — bornes IQR apprises sur Train)
              </h4>
              <p class="text-xs text-[var(--ink-secondary)] mt-0.5">
                TP1 : plafonner les variables continues (ex: price, area) aux bornes [Q1-1.5*IQR ; Q3+1.5*IQR] et conserver les variables discrètes réelles.
              </p>
            </div>
            <div class="flex items-center gap-2">
              <select
                value={outlierMethod}
                onChange={(e) => setOutlierMethod((e.target as HTMLSelectElement).value as any)}
                class="dl-select text-xs font-mono-data"
              >
                <option value="iqr_clip">Plafonner aux bornes IQR (Clipping)</option>
                <option value="keep">Conserver (valeurs réelles)</option>
                <option value="drop">Supprimer lignes outliers (Train)</option>
              </select>
              <button
                type="button"
                disabled={busy}
                onClick={() => runAction('/api/preprocess/outliers', { columns: outlierCols, method: outlierMethod }, true)}
                class="dl-btn-primary"
              >
                Appliquer Outliers
              </button>
            </div>
          </div>

          <div class="flex flex-wrap gap-1.5">
            {status.numeric_non_encoded_cols.map((c) => {
              const sel = outlierCols.includes(c);
              return (
                <button
                  key={c}
                  type="button"
                  onClick={() =>
                    setOutlierCols((prev) => (prev.includes(c) ? prev.filter((x) => x !== c) : [...prev, c]))
                  }
                  class={`px-2.5 py-1 rounded text-xs font-mono-data border cursor-pointer ${
                    sel
                      ? 'border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--ink-primary)]'
                      : 'border-[var(--border-hairline)] text-[var(--ink-muted)]'
                  }`}
                >
                  {c}
                </button>
              );
            })}
          </div>

          {outlierComparison && outlierComparison.before.length > 0 && (
            <div class="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2">
              {outlierComparison.before.slice(0, 4).map((b, i) => (
                <div key={b.column} class="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  <BoxplotChart item={b} titleSuffix="(avant)" accentSeries="3" />
                  {outlierComparison.after[i] && (
                    <BoxplotChart item={outlierComparison.after[i]} titleSuffix="(après)" accentSeries="1" />
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* C4. Normalization */}
        <div class="recessed-plate rounded-md p-4 flex flex-col gap-3">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h4 class="font-mono-data text-xs font-semibold uppercase text-[var(--ink-primary)]">
                4. Normalisation (uniquement valeurs numériques non encodées)
              </h4>
              <p class="text-xs text-[var(--ink-secondary)] mt-0.5">
                Colonnes éligibles : {status.numeric_non_encoded_cols.join(', ') || 'aucune'} | Colonnes encodées exclues : {status.encoded_cols.length}
              </p>
            </div>
            <div class="flex items-center gap-2">
              <select
                value={normMethod}
                onChange={(e) => setNormMethod((e.target as HTMLSelectElement).value as any)}
                class="dl-select text-xs font-mono-data"
              >
                <option value="zscore">Z-Score (StandardScaler — robuste outliers modérés)</option>
                <option value="minmax">Min-Max [0, 1] (sensible aux outliers)</option>
              </select>
              <button
                type="button"
                disabled={busy || status.numeric_non_encoded_cols.length === 0}
                onClick={() => runAction('/api/preprocess/normalize', { method: normMethod })}
                class="dl-btn-primary"
              >
                Normaliser (fit Train)
              </button>
            </div>
          </div>

          {status.normalization_proof.length > 0 && (
            <div class="overflow-x-auto pt-2">
              <div class="font-mono-data text-[10px] uppercase tracking-wider text-[var(--status-ok)] mb-1.5">
                {status.scaler_method === 'minmax'
                  ? 'PREUVE ANTI-DATA-LEAKAGE : TRAIN BORNÉ SUR [0 ; 1] VS TEST TRANSFORMÉ AVEC MIN/MAX DU TRAIN'
                  : 'PREUVE ANTI-DATA-LEAKAGE : TRAIN (MOY=0, STD=1) VS TEST TRANSFORMÉ AVEC PARAMÈTRES TRAIN'}
              </div>
              <table class="w-full text-left border-collapse text-xs font-mono-data tabular-nums">
                <thead>
                  <tr class="border-b border-[var(--border-hairline)] text-[var(--ink-muted)]">
                    <th class="py-1.5 pr-3">Attribut</th>
                    {status.scaler_method === 'minmax' ? (
                      <>
                        <th class="py-1.5 px-2">Plage Train</th>
                        <th class="py-1.5 px-2">Train Moy</th>
                        <th class="py-1.5 px-2">Test Moy</th>
                        <th class="py-1.5 pl-2">Plage Test</th>
                      </>
                    ) : (
                      <>
                        <th class="py-1.5 px-2">Train Moy</th>
                        <th class="py-1.5 px-2">Train Std</th>
                        <th class="py-1.5 px-2">Test Moy</th>
                        <th class="py-1.5 px-2">Test Std</th>
                        <th class="py-1.5 pl-2">Plage Test</th>
                      </>
                    )}
                  </tr>
                </thead>
                <tbody>
                  {status.normalization_proof.map((p) => (
                    <tr key={p.column} class="border-b border-[var(--border-hairline)]/50">
                      <td class="py-1.5 pr-3 font-semibold text-[var(--ink-primary)]">{p.column}</td>
                      {status.scaler_method === 'minmax' ? (
                        <>
                          <td class="py-1.5 px-2 text-[var(--accent)]">
                            [{p.train_min.toFixed(2)} ; {p.train_max.toFixed(2)}]
                          </td>
                          <td class="py-1.5 px-2 text-[var(--ink-secondary)]">{p.train_mean.toFixed(3)}</td>
                          <td class="py-1.5 px-2 text-[var(--ink-secondary)]">{p.test_mean.toFixed(3)}</td>
                          <td class="py-1.5 pl-2 text-[var(--ink-muted)]">
                            [{p.test_min.toFixed(2)} ; {p.test_max.toFixed(2)}]
                          </td>
                        </>
                      ) : (
                        <>
                          <td class="py-1.5 px-2 text-[var(--accent)]">{p.train_mean.toFixed(3)}</td>
                          <td class="py-1.5 px-2 text-[var(--accent)]">{p.train_std.toFixed(3)}</td>
                          <td class="py-1.5 px-2 text-[var(--ink-secondary)]">{p.test_mean.toFixed(3)}</td>
                          <td class="py-1.5 px-2 text-[var(--ink-secondary)]">{p.test_std.toFixed(3)}</td>
                          <td class="py-1.5 pl-2 text-[var(--ink-muted)]">
                            [{p.test_min.toFixed(2)} ; {p.test_max.toFixed(2)}]
                          </td>
                        </>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </section>

      {/* Pipeline audit history */}
      {status.history.length > 0 && (
        <div class="glass-plate rounded-lg p-4 flex flex-col gap-2">
          <span class="font-mono-data text-[11px] uppercase tracking-wider text-[var(--ink-secondary)]">
            JOURNAL DU PIPELINE ({status.history.length} OPÉRATION(S))
          </span>
          <div class="flex flex-col gap-1.5 max-h-40 overflow-y-auto">
            {status.history.map((h) => (
              <div key={h.id} class="flex flex-wrap items-center justify-between gap-2 text-xs font-mono-data py-1 border-b border-[var(--border-hairline)]/50">
                <span>
                  <span class="text-[var(--accent)] mr-2">#{h.id}</span>
                  <span class="text-[var(--ink-primary)]">{h.detail}</span>
                </span>
                <span class="text-[var(--ink-muted)] tabular-nums">
                  {h.shape_before ? `${h.shape_before[0]}×${h.shape_before[1]}` : ''} &rarr;{' '}
                  {h.shape_after ? `${h.shape_after[0]}×${h.shape_after[1]}` : ''}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
