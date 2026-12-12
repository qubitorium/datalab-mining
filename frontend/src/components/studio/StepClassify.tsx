import { useEffect, useState } from 'preact/hooks';
import { apiFetch } from './api';
import { LineMetricChart } from '../charts/LineMetricChart';
import { DecisionTreeSvg } from '../charts/DecisionTreeSvg';
import type { KnnSweepResult, PipelineStatus, TrainedModelSummary, TreeSweepResult } from './types';

interface Props {
  status: PipelineStatus | null;
  models: Record<string, TrainedModelSummary>;
  onModelTrained: (model: TrainedModelSummary, status: PipelineStatus, msg: string) => void | Promise<void>;
  onError: (msg: string) => void;
  onNext: () => void;
}

type AlgoTab = 'knn' | 'naive_bayes' | 'c45' | 'cart';

export function StepClassify({ status, models, onModelTrained, onError, onNext }: Props) {
  const [algo, setAlgo] = useState<AlgoTab>('knn');
  const [busy, setBusy] = useState(false);

  // KNN state
  const [knnSweep, setKnnSweep] = useState<KnnSweepResult | null>(null);
  const [kValue, setKValue] = useState(5);
  const [knnMetric, setKnnMetric] = useState('euclidean');
  const [knnWeights, setKnnWeights] = useState('uniform');

  // NB state
  const [nbVariant, setNbVariant] = useState('gaussian');

  // Trees state
  const [c45Sweep, setC45Sweep] = useState<TreeSweepResult | null>(null);
  const [cartSweep, setCartSweep] = useState<TreeSweepResult | null>(null);
  const [c45Depth, setC45Depth] = useState(3);
  const [cartDepth, setCartDepth] = useState(3);
  const [minSamplesSplit, setMinSamplesSplit] = useState(2);

  const maxKAllowed = Math.max(1, Math.min(25, (status?.train_shape?.[0] ?? 25) - 1));

  useEffect(() => {
    setKnnSweep(null);
    setC45Sweep(null);
    setCartSweep(null);
    setKValue((prev) => Math.min(prev, maxKAllowed));
  }, [status?.dataset_name, status?.train_shape?.[0]]);

  if (!status || !status.dataset_loaded) {
    return (
      <div class="glass-plate rounded-lg p-8 text-center text-sm text-[var(--ink-secondary)]">
        Importez et prétraitez d'abord un jeu de données (Étapes 01 à 03).
      </div>
    );
  }

  if (!status.ready_for_models) {
    return (
      <div class="glass-plate rounded-lg p-8 flex flex-col items-center gap-3 text-center">
        <span class="font-mono-data text-xs uppercase tracking-wider text-[var(--status-warn)]">
          PRÉREQUIS MANQUANT AVANT CLASSIFICATION
        </span>
        <p class="text-sm text-[var(--ink-primary)] max-w-xl">
          Pour lancer KNN, Naïve Bayes, C4.5 ou CART sans erreur ni fuite de données, vérifiez à l'étape 03 que :
        </p>
        <ul class="text-xs font-mono-data text-[var(--ink-secondary)] space-y-1">
          <li>1. La séparation Train / Test est verrouillée ({status.split_locked ? 'OK' : 'À faire'})</li>
          <li>2. Aucune valeur manquante ne subsiste (Train NaN={status.train_nan}, Test NaN={status.test_nan})</li>
          <li>3. Toutes les variables catégorielles sont encodées ({status.post_split_categorical.length} restante(s))</li>
        </ul>
      </div>
    );
  }

  async function runKnnSweep() {
    setBusy(true);
    try {
      const res = await apiFetch<KnnSweepResult>('/api/models/knn/sweep', {
        method: 'POST',
        body: JSON.stringify({ k_max: 20, cv: 5, metric: knnMetric, weights: knnWeights }),
      });
      setKnnSweep(res);
      setKValue(res.best_k);
    } catch (e: any) {
      onError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function trainKnn() {
    setBusy(true);
    try {
      const res = await apiFetch<{ model: TrainedModelSummary; status: PipelineStatus }>('/api/models/knn/train', {
        method: 'POST',
        body: JSON.stringify({ k: kValue, metric: knnMetric, weights: knnWeights }),
      });
      onModelTrained(res.model, res.status, `Modèle ${res.model.name} entraîné (Exactitude ${(res.model.metrics.accuracy * 100).toFixed(1)}%).`);
    } catch (e: any) {
      onError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function trainNb() {
    setBusy(true);
    try {
      const res = await apiFetch<{ model: TrainedModelSummary; status: PipelineStatus }>('/api/models/naive-bayes/train', {
        method: 'POST',
        body: JSON.stringify({ variant: nbVariant }),
      });
      onModelTrained(res.model, res.status, `Modèle ${res.model.name} entraîné (Exactitude ${(res.model.metrics.accuracy * 100).toFixed(1)}%).`);
    } catch (e: any) {
      onError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function runTreeSweep(algorithm: 'c45' | 'cart') {
    setBusy(true);
    try {
      const res = await apiFetch<TreeSweepResult>('/api/models/tree/sweep', {
        method: 'POST',
        body: JSON.stringify({ algorithm }),
      });
      if (algorithm === 'c45') {
        setC45Sweep(res);
      } else {
        setCartSweep(res);
      }
    } catch (e: any) {
      onError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function trainTree(algorithm: 'c45' | 'cart') {
    setBusy(true);
    const depth = algorithm === 'c45' ? c45Depth : cartDepth;
    try {
      const res = await apiFetch<{ model: TrainedModelSummary; status: PipelineStatus }>('/api/models/tree/train', {
        method: 'POST',
        body: JSON.stringify({ algorithm, max_depth: depth, min_samples_split: minSamplesSplit }),
      });
      onModelTrained(res.model, res.status, `Modèle ${res.model.name} entraîné (Exactitude ${(res.model.metrics.accuracy * 100).toFixed(1)}%).`);
    } catch (e: any) {
      onError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function trainAllModels() {
    setBusy(true);
    try {
      const kSafe = Math.min(kValue, maxKAllowed);
      const rKnn = await apiFetch<{ model: TrainedModelSummary; status: PipelineStatus }>('/api/models/knn/train', {
        method: 'POST',
        body: JSON.stringify({ k: kSafe, metric: knnMetric, weights: knnWeights }),
      });
      await onModelTrained(rKnn.model, rKnn.status, `Modèle ${rKnn.model.name} entraîné.`);

      const rNb = await apiFetch<{ model: TrainedModelSummary; status: PipelineStatus }>('/api/models/naive-bayes/train', {
        method: 'POST',
        body: JSON.stringify({ variant: 'gaussian' }),
      });
      await onModelTrained(rNb.model, rNb.status, `Modèle ${rNb.model.name} entraîné.`);

      const rC45 = await apiFetch<{ model: TrainedModelSummary; status: PipelineStatus }>('/api/models/tree/train', {
        method: 'POST',
        body: JSON.stringify({ algorithm: 'c45', max_depth: c45Depth, min_samples_split: minSamplesSplit }),
      });
      await onModelTrained(rC45.model, rC45.status, `Modèle ${rC45.model.name} entraîné.`);

      const rCart = await apiFetch<{ model: TrainedModelSummary; status: PipelineStatus }>('/api/models/tree/train', {
        method: 'POST',
        body: JSON.stringify({ algorithm: 'cart', max_depth: cartDepth, min_samples_split: minSamplesSplit }),
      });
      await onModelTrained(
        rCart.model,
        rCart.status,
        'Les 4 classifieurs (KNN, Naïve Bayes, C4.5, CART) ont été entraînés avec succès.'
      );
    } catch (e: any) {
      onError(e.message);
    } finally {
      setBusy(false);
    }
  }

  const algos: { id: AlgoTab; label: string; code: string }[] = [
    { id: 'knn', label: 'K-Plus Proches Voisins (KNN)', code: 'KNN' },
    { id: 'naive_bayes', label: 'Naïve Bayes', code: 'NB' },
    { id: 'c45', label: 'Arbre C4.5 (Entropie)', code: 'C4.5' },
    { id: 'cart', label: 'Arbre CART (Gini)', code: 'CART' },
  ];

  const activeTreeModel = algo === 'c45' ? models.c45 : algo === 'cart' ? models.cart : null;
  const activeTreeSweep = algo === 'c45' ? c45Sweep : algo === 'cart' ? cartSweep : null;

  return (
    <div class="flex flex-col gap-6">
      <div class="flex flex-wrap items-end justify-between gap-4 border-b border-[var(--border-hairline)] pb-4">
        <div>
          <span class="font-mono-data text-[11px] uppercase tracking-[0.14em] text-[var(--accent)]">
            04 / ALGORITHMES DE CLASSIFICATION
          </span>
          <h2 class="font-display text-2xl sm:text-3xl font-extrabold tracking-tight text-[var(--ink-primary)] mt-1">
            Entraîner et calibrer les 4 classifieurs
          </h2>
          <p class="text-sm text-[var(--ink-secondary)] mt-1">
            Validation croisée pour k, probabilités bayésiennes, et courbes de profondeur + visualisation d'arbres C4.5 / CART.
          </p>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <button type="button" disabled={busy} onClick={trainAllModels} class="dl-btn-ghost">
            {busy ? 'Entraînement...' : 'Entraîner les 4 modèles'}
          </button>
          {Object.keys(models).length > 0 && (
            <button type="button" onClick={onNext} class="dl-btn-primary">
              Passer à 05 / Évaluation & Comparaison &rarr;
            </button>
          )}
        </div>
      </div>

      {/* Algorithm tabs */}
      <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {algos.map((a) => {
          const trained = Boolean(models[a.id]);
          const active = algo === a.id;
          return (
            <button
              key={a.id}
              type="button"
              onClick={() => setAlgo(a.id)}
              class={`glass-plate rounded-lg p-3.5 text-left transition-colors cursor-pointer flex flex-col gap-1 ${
                active ? 'border-[var(--accent)] ring-1 ring-[var(--accent)]' : 'hover:border-[var(--border-strong)]'
              }`}
            >
              <div class="flex items-center justify-between font-mono-data text-[11px]">
                <span class={active ? 'text-[var(--accent)] font-semibold' : 'text-[var(--ink-muted)]'}>{a.code}</span>
                {trained && (
                  <span class="text-[var(--status-ok)] tabular-nums">
                    {(models[a.id].metrics.accuracy * 100).toFixed(1)}%
                  </span>
                )}
              </div>
              <span class="font-display text-sm font-bold text-[var(--ink-primary)]">{a.label}</span>
            </button>
          );
        })}
      </div>

      {/* KNN PANEL */}
      {algo === 'knn' && (
        <div class="flex flex-col gap-4">
          <div class="glass-plate rounded-lg p-5 flex flex-col gap-4">
            <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-hairline)] pb-3">
              <div>
                <h3 class="font-display text-lg font-bold text-[var(--ink-primary)]">K-Nearest Neighbors (KNN)</h3>
                <p class="text-xs text-[var(--ink-secondary)]">
                  Sélectionne le meilleur k par validation croisée (CV=5) sur Train uniquement avant évaluation sur Test.
                </p>
              </div>
              <div class="flex flex-wrap gap-2">
                <button type="button" disabled={busy} onClick={runKnnSweep} class="dl-btn-ghost">
                  Balayer k (1..20)
                </button>
                <button type="button" disabled={busy} onClick={trainKnn} class="dl-btn-primary">
                  Entraîner KNN (k={kValue})
                </button>
              </div>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs font-mono-data">
              <label class="flex flex-col gap-1.5">
                <div class="flex justify-between">
                  <span class="text-[var(--ink-secondary)]">Nombre de voisins (k)</span>
                  <span class="text-[var(--accent)] font-bold tabular-nums">{kValue}</span>
                </div>
                <input
                  type="range"
                  min="1"
                  max={maxKAllowed}
                  value={Math.min(kValue, maxKAllowed)}
                  onInput={(e) => setKValue(Number((e.target as HTMLInputElement).value))}
                  class="dl-range my-2"
                />
              </label>

              <label class="flex flex-col gap-1.5">
                <span class="text-[var(--ink-secondary)]">Distance</span>
                <select value={knnMetric} onChange={(e) => setKnnMetric((e.target as HTMLSelectElement).value)} class="dl-select text-xs">
                  <option value="euclidean">Euclidienne (L2)</option>
                  <option value="manhattan">Manhattan (L1)</option>
                  <option value="minkowski">Minkowski</option>
                </select>
              </label>

              <label class="flex flex-col gap-1.5">
                <span class="text-[var(--ink-secondary)]">Pondération des voisins</span>
                <select value={knnWeights} onChange={(e) => setKnnWeights((e.target as HTMLSelectElement).value)} class="dl-select text-xs">
                  <option value="uniform">Uniforme (vote majoritaire)</option>
                  <option value="distance">Inverse de la distance</option>
                </select>
              </label>
            </div>

            {knnSweep && (
              <div class="recessed-plate rounded p-3 text-xs font-mono-data flex flex-wrap items-center justify-between gap-2">
                <span class="text-[var(--ink-primary)]">
                  Meilleur k (CV={knnSweep.cv}) : <strong class="text-[var(--accent)]">k = {knnSweep.best_k}</strong> (Précision moy. {(knnSweep.best_accuracy * 100).toFixed(1)}%)
                </span>
                <span class="text-[var(--ink-secondary)]">{knnSweep.odd_k_hint}</span>
              </div>
            )}
          </div>

          {knnSweep && (
            <LineMetricChart
              title="Précision en fonction du nombre de voisins (k) — Train vs CV"
              subtitle={`Validation croisée (${knnSweep.cv}-fold) sur Train — observez le surapprentissage à k=1`}
              xLabel="Nombre de voisins (k)"
              yLabel="Exactitude"
              points={knnSweep.points}
              xKey="k"
              highlightX={knnSweep.best_k}
              series={[
                { key: 'accuracy', label: 'Exactitude CV', color: 'var(--series-1)' },
                { key: 'train_accuracy', label: 'Exactitude Train', color: 'var(--series-2)' },
              ]}
            />
          )}
        </div>
      )}

      {/* NAIVE BAYES PANEL */}
      {algo === 'naive_bayes' && (
        <div class="glass-plate rounded-lg p-5 flex flex-col gap-4">
          <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-hairline)] pb-3">
            <div>
              <h3 class="font-display text-lg font-bold text-[var(--ink-primary)]">Classifieur Naïve Bayes</h3>
              <p class="text-xs text-[var(--ink-secondary)]">
                Modèle probabiliste maximisant P(c) &times; &prod; P(x_i | c). GaussianNB convient aux attributs continus normalisés.
              </p>
            </div>
            <button type="button" disabled={busy} onClick={trainNb} class="dl-btn-primary">
              Entraîner Naïve Bayes
            </button>
          </div>

          <div class="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs font-mono-data">
            {[
              { id: 'gaussian', title: 'GaussianNB (TP2)', desc: 'Loi normale par attribut — recommandé après normalisation Z-Score ou données mixtes.' },
              { id: 'multinomial', title: 'MultinomialNB', desc: 'Adapté aux comptages positifs (>= 0). Incompatible avec valeurs négatives (Z-Score).' },
              { id: 'bernoulli', title: 'BernoulliNB', desc: 'Adapté aux attributs binaires (0/1) comme vote.arff après encodage.' },
            ].map((v) => (
              <button
                key={v.id}
                type="button"
                onClick={() => setNbVariant(v.id)}
                class={`recessed-plate rounded-md p-3.5 text-left cursor-pointer border transition-colors ${
                  nbVariant === v.id ? 'border-[var(--accent)] bg-[var(--accent-soft)]' : 'border-[var(--border-hairline)]'
                }`}
              >
                <div class="font-bold text-[var(--ink-primary)]">{v.title}</div>
                <p class="text-[var(--ink-secondary)] mt-1 font-sans-ui leading-relaxed">{v.desc}</p>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* C4.5 / CART PANELS */}
      {(algo === 'c45' || algo === 'cart') && (
        <div class="flex flex-col gap-4">
          <div class="glass-plate rounded-lg p-5 flex flex-col gap-4">
            <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-hairline)] pb-3">
              <div>
                <h3 class="font-display text-lg font-bold text-[var(--ink-primary)]">
                  {algo === 'c45'
                    ? 'Arbre de décision C4.5 (criterion = entropy)'
                    : 'Arbre de décision CART (criterion = gini)'}
                </h3>
                <p class="text-xs text-[var(--ink-secondary)]">
                  {algo === 'c45'
                    ? "Sélectionne l'attribut maximisant le gain d'information basé sur l'entropie (TP3)."
                    : "Construit un arbre binaire minimisant l'impureté de Gini à chaque coupure (TP3)."}
                </p>
              </div>
              <div class="flex flex-wrap gap-2">
                <button type="button" disabled={busy} onClick={() => runTreeSweep(algo)} class="dl-btn-ghost">
                  Analyser profondeurs (1..Max)
                </button>
                <button type="button" disabled={busy} onClick={() => trainTree(algo)} class="dl-btn-primary">
                  Entraîner {algo === 'c45' ? 'C4.5' : 'CART'} (prof={algo === 'c45' ? c45Depth : cartDepth})
                </button>
              </div>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs font-mono-data">
              <label class="flex flex-col gap-1.5">
                <div class="flex justify-between">
                  <span class="text-[var(--ink-secondary)]">Profondeur maximale (max_depth)</span>
                  <span class="text-[var(--accent)] font-bold tabular-nums">
                    {algo === 'c45' ? c45Depth : cartDepth}
                  </span>
                </div>
                <input
                  type="range"
                  min="1"
                  max={activeTreeSweep ? Math.max(8, activeTreeSweep.max_possible_depth) : 12}
                  value={algo === 'c45' ? c45Depth : cartDepth}
                  onInput={(e) => {
                    const v = Number((e.target as HTMLInputElement).value);
                    if (algo === 'c45') setC45Depth(v);
                    else setCartDepth(v);
                  }}
                  class="dl-range my-2"
                />
                <span class="text-[11px] text-[var(--ink-muted)] font-sans-ui">
                  TP3 : une profondeur de 2 à 4 assure une excellente lisibilité tout en limitant le surapprentissage.
                </span>
              </label>

              <label class="flex flex-col gap-1.5">
                <div class="flex justify-between">
                  <span class="text-[var(--ink-secondary)]">min_samples_split</span>
                  <span class="text-[var(--ink-primary)] font-bold tabular-nums">{minSamplesSplit}</span>
                </div>
                <input
                  type="range"
                  min="2"
                  max="20"
                  value={minSamplesSplit}
                  onInput={(e) => setMinSamplesSplit(Number((e.target as HTMLInputElement).value))}
                  class="dl-range my-2"
                />
              </label>
            </div>

            {activeTreeSweep && (
              <div class="recessed-plate rounded p-3 text-xs font-mono-data flex flex-wrap items-center justify-between gap-2">
                <span>
                  Profondeur max sans limite : <strong>{activeTreeSweep.max_possible_depth}</strong> | Meilleure profondeur test :{' '}
                  <strong class="text-[var(--accent)]">{activeTreeSweep.best_depth}</strong> (Exactitude {(activeTreeSweep.best_accuracy * 100).toFixed(1)}%)
                </span>
                <button
                  type="button"
                  onClick={() => {
                    if (algo === 'c45') setC45Depth(activeTreeSweep.best_depth);
                    else setCartDepth(activeTreeSweep.best_depth);
                  }}
                  class="dl-btn-ghost !py-1 !px-2 !text-[10px]"
                >
                  Appliquer prof={activeTreeSweep.best_depth}
                </button>
              </div>
            )}
          </div>

          {activeTreeSweep && (
            <LineMetricChart
              title={`Évolution des métriques selon la profondeur (${algo === 'c45' ? 'C4.5' : 'CART'}) — Train vs Test`}
              subtitle="Comparaison Train vs Test (Exactitude, Précision, Rappel, F1) pour repérer le surapprentissage"
              xLabel="Profondeur de l'arbre"
              yLabel="Score"
              points={activeTreeSweep.points}
              xKey="depth"
              highlightX={activeTreeSweep.best_depth}
              series={[
                { key: 'train_accuracy', label: 'Exactitude Train', color: 'var(--ink-secondary)' },
                { key: 'accuracy', label: 'Exactitude Test', color: 'var(--series-1)' },
                { key: 'precision', label: 'Précision', color: 'var(--series-2)' },
                { key: 'recall', label: 'Rappel', color: 'var(--series-3)' },
                { key: 'f1', label: 'F1-Score', color: 'var(--series-4)' },
              ]}
            />
          )}

          {activeTreeModel?.tree && (
            <DecisionTreeSvg
              tree={activeTreeModel.tree}
              title={`Visualisation interactive — ${activeTreeModel.name}`}
            />
          )}
        </div>
      )}
    </div>
  );
}
