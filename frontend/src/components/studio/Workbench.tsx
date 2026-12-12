import { useEffect, useState } from 'preact/hooks';
import { apiFetch } from './api';
import { StepImport } from './StepImport';
import { StepExplore } from './StepExplore';
import { StepPreprocess } from './StepPreprocess';
import { StepClassify } from './StepClassify';
import { StepEvaluate } from './StepEvaluate';
import { StepPredict } from './StepPredict';
import type { EdaOverview, PipelineStatus, SampleDataset, TrainedModelSummary } from './types';

type StepId = 1 | 2 | 3 | 4 | 5 | 6;

const STEPS: { id: StepId; code: string; label: string }[] = [
  { id: 1, code: '01', label: 'Import' },
  { id: 2, code: '02', label: 'Visualisation' },
  { id: 3, code: '03', label: 'Prétraitement' },
  { id: 4, code: '04', label: 'Classification' },
  { id: 5, code: '05', label: 'Évaluation' },
  { id: 6, code: '06', label: 'Prédiction' },
];

export function Workbench() {
  const [step, setStep] = useState<StepId>(1);
  const [theme, setTheme] = useState<'dark' | 'light'>('light');
  const [samples, setSamples] = useState<SampleDataset[]>([]);
  const [overview, setOverview] = useState<EdaOverview | null>(null);
  const [status, setStatus] = useState<PipelineStatus | null>(null);
  const [models, setModels] = useState<Record<string, TrainedModelSummary>>({});
  const [comparison, setComparison] = useState<{ models: any[]; best_key: string | null } | null>(null);
  const [toast, setToast] = useState<{ kind: 'ok' | 'err'; text: string } | null>(null);

  useEffect(() => {
    const cur = (document.documentElement.getAttribute('data-theme') as 'dark' | 'light') || 'light';
    setTheme(cur);

    // Fetch sample catalog & check URL query ?sample=
    (async () => {
      try {
        const sRes = await apiFetch<{ samples: SampleDataset[] }>('/api/samples');
        setSamples(sRes.samples || []);

        const params = new URLSearchParams(window.location.search);
        const autoSample = params.get('sample');
        if (autoSample) {
          const loaded = await apiFetch<{ message: string; overview: EdaOverview; status: PipelineStatus }>(
            '/api/dataset/load-sample',
            { method: 'POST', body: JSON.stringify({ sample_id: autoSample }) }
          );
          setOverview(loaded.overview);
          setStatus(loaded.status);
          setStep(2);
          showToast('ok', loaded.message);
          try {
            window.history.replaceState({}, '', '/studio');
          } catch {}
          return;
        }

        // Restore existing session if already active
        const st = await apiFetch<PipelineStatus>('/api/pipeline/status');
        setStatus(st);
        if (st.dataset_loaded) {
          const [ov, comp] = await Promise.all([
            apiFetch<EdaOverview>('/api/eda/overview'),
            apiFetch<{ models: Record<string, TrainedModelSummary>; comparison: any }>('/api/models/comparison'),
          ]);
          setOverview(ov);
          setModels(comp.models || {});
          setComparison(comp.comparison || null);
        }
      } catch (e: any) {
        showToast('err', e.message || 'Impossible de joindre le serveur Flask.');
      }
    })();
  }, []);

  useEffect(() => {
    if (toast?.kind !== 'ok') return;
    const t = setTimeout(() => setToast(null), 6000);
    return () => clearTimeout(t);
  }, [toast]);

  useEffect(() => {
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    window.scrollTo({ top: 0, behavior: reduced ? 'auto' : 'smooth' });
  }, [step]);

  function toggleTheme() {
    const next = theme === 'dark' ? 'light' : 'dark';
    setTheme(next);
    document.documentElement.setAttribute('data-theme', next);
    try {
      localStorage.setItem('datalab-theme', next);
    } catch {}
  }

  function showToast(kind: 'ok' | 'err', text: string) {
    setToast({ kind, text });
  }

  function handleDatasetLoaded(ov: EdaOverview, st: PipelineStatus, msg: string) {
    setOverview(ov);
    setStatus(st);
    setModels({});
    setComparison(null);
    showToast('ok', msg);
    setStep(2);
  }

  function handleDatasetUpdated(ov: EdaOverview, st: PipelineStatus, msg: string) {
    setOverview(ov);
    setStatus(st);
    setModels({});
    setComparison(null);
    showToast('ok', msg);
  }

  function handlePreprocessUpdate(ov: EdaOverview | null, st: PipelineStatus, msg: string) {
    if (ov) setOverview(ov);
    setStatus(st);
    // Invalidate local models cache if pipeline changed
    if (st.trained_model_keys.length === 0) {
      setModels({});
      setComparison(null);
    }
    showToast('ok', msg);
  }

  async function handleModelTrained(model: TrainedModelSummary, st: PipelineStatus, msg: string) {
    setStatus(st);
    setModels((prev) => ({ ...prev, [model.key]: model }));
    try {
      const comp = await apiFetch<{ comparison: any }>('/api/models/comparison');
      setComparison(comp.comparison);
    } catch {}
    showToast('ok', msg);
  }

  return (
    <div class="min-h-screen flex flex-col">
      {/* Top Frosted Glass Telemetry Bar */}
      <header class="sticky top-0 z-40 glass-plate-strong border-x-0 border-t-0">
        <div class="max-w-[1440px] mx-auto px-4 sm:px-6 h-14 flex items-center justify-between gap-4">
          <div class="flex items-center gap-4 min-w-0">
            <a
              href="/"
              class="font-display font-extrabold text-base tracking-tight text-[var(--ink-primary)] hover:text-[var(--accent)] transition-colors shrink-0"
            >
              DataLab
            </a>
            <span class="hidden sm:inline-block h-4 w-px bg-[var(--border-strong)]" />
            <div class="hidden md:flex items-center gap-3 font-mono-data text-xs text-[var(--ink-secondary)] tabular-nums truncate">
              {status?.dataset_loaded ? (
                <>
                  <span class="text-[var(--ink-primary)] font-medium truncate max-w-[190px]">
                    {status.dataset_name}
                  </span>
                  <span class="text-[var(--ink-muted)]">|</span>
                  <span>
                    {status.shape?.[0]} × {status.shape?.[1]}
                  </span>
                  <span class="text-[var(--ink-muted)]">|</span>
                  <span>
                    {status.split_locked
                      ? `SPLIT ${Math.round((1 - status.test_size) * 100)}/${Math.round(status.test_size * 100)}`
                      : 'PRÉ-SPLIT'}
                  </span>
                  <span class="text-[var(--ink-muted)]">|</span>
                  <span class={status.split_locked ? 'text-[var(--status-ok)]' : 'text-[var(--ink-secondary)]'}>
                    {status.split_locked ? 'BOUCLIER ANTI-FUITE ACTIF' : 'PRÉPARATION'}
                  </span>
                </>
              ) : (
                <span>Aucun jeu de données actif</span>
              )}
            </div>
          </div>

          <div class="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={toggleTheme}
              class="dl-btn-ghost !p-2 inline-flex items-center justify-center w-8 h-8"
              aria-label={theme === 'dark' ? 'Passer au thème clair' : 'Passer au thème sombre'}
              title={theme === 'dark' ? 'Passer au thème clair' : 'Passer au thème sombre'}
            >
              {theme === 'dark' ? (
                <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                  <circle cx="12" cy="12" r="4" />
                  <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" />
                </svg>
              ) : (
                <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                  <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
                </svg>
              )}
            </button>
          </div>
        </div>
      </header>

      {/* Main Studio Shell */}
      <div class="max-w-[1440px] w-full mx-auto px-4 sm:px-6 py-6 flex-1 grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Navigation Rail (ZERO radio dots — pure monospace numbering & hairline bar) */}
        <aside class="lg:col-span-3 xl:col-span-2 lg:sticky lg:top-20 flex flex-row lg:flex-col gap-1.5 overflow-x-auto pb-2 lg:pb-0">
          {STEPS.map((s) => {
            const active = step === s.id;
            const disabled =
              (s.id >= 2 && !status?.dataset_loaded) ||
              (s.id === 5 && Object.keys(models).length === 0) ||
              (s.id === 6 && Object.keys(models).length === 0);

            return (
              <button
                key={s.id}
                type="button"
                disabled={disabled}
                onClick={() => setStep(s.id)}
                class={`relative text-left px-3.5 py-2.5 rounded-md transition-colors cursor-pointer shrink-0 lg:w-full border ${
                  active
                    ? 'glass-plate border-[var(--accent-border)] text-[var(--ink-primary)]'
                    : 'border-transparent hover:bg-[var(--bg-recessed)] text-[var(--ink-secondary)] disabled:opacity-35 disabled:cursor-not-allowed'
                }`}
              >
                {active && (
                  <span
                    aria-hidden="true"
                    class="hidden lg:block absolute left-0 top-2 bottom-2 w-0.5 bg-[var(--accent)]"
                  />
                )}
                <div class="flex items-baseline gap-2.5 font-mono-data">
                  <span class={`text-[11px] ${active ? 'text-[var(--accent)] font-bold' : 'text-[var(--ink-muted)]'}`}>
                    {s.code}
                  </span>
                  <span class={`text-xs ${active ? 'font-semibold text-[var(--ink-primary)]' : ''}`}>{s.label}</span>
                </div>
              </button>
            );
          })}

          {status?.dataset_loaded && (
            <div class="hidden lg:flex flex-col gap-1.5 mt-4 pt-4 border-t border-[var(--border-hairline)] font-mono-data text-[11px] text-[var(--ink-secondary)] px-2">
              <div class="flex justify-between">
                <span>Split</span>
                <span class={status.split_locked ? 'text-[var(--status-ok)]' : 'text-[var(--ink-muted)]'}>
                  {status.split_locked ? 'VERROUILLÉ' : 'OUVERT'}
                </span>
              </div>
              <div class="flex justify-between">
                <span>Imputation</span>
                <span>{status.missing_applied ? 'OK' : '—'}</span>
              </div>
              <div class="flex justify-between">
                <span>Outliers</span>
                <span>{status.outliers_applied ? 'OK' : '—'}</span>
              </div>
              <div class="flex justify-between">
                <span>Encodage</span>
                <span>{status.encoding_applied ? 'OK' : '—'}</span>
              </div>
              <div class="flex justify-between">
                <span>Normalisation</span>
                <span>{status.normalization_applied ? status.scaler_method?.toUpperCase() : '—'}</span>
              </div>
              <div class="flex justify-between">
                <span>Modèles</span>
                <span class="text-[var(--accent)]">{Object.keys(models).length} / 4</span>
              </div>
            </div>
          )}
        </aside>

        {/* Active Step Content */}
        <main class="lg:col-span-9 xl:col-span-10 min-w-0 flex flex-col gap-5">
          {step === 1 && (
            <StepImport
              samples={samples}
              overview={overview}
              status={status}
              onLoaded={handleDatasetLoaded}
              onUpdated={handleDatasetUpdated}
              onError={(m) => showToast('err', m)}
              onNext={() => setStep(2)}
            />
          )}

          {step === 2 && (
            <StepExplore
              overview={overview}
              onError={(m) => showToast('err', m)}
              onNext={() => setStep(3)}
            />
          )}

          {step === 3 && (
            <StepPreprocess
              overview={overview}
              status={status}
              onUpdate={handlePreprocessUpdate}
              onError={(m) => showToast('err', m)}
              onNext={() => setStep(4)}
            />
          )}

          {step === 4 && (
            <StepClassify
              status={status}
              models={models}
              onModelTrained={handleModelTrained}
              onError={(m) => showToast('err', m)}
              onNext={() => setStep(5)}
            />
          )}

          {step === 5 && (
            <StepEvaluate
              models={models}
              comparison={comparison}
              onNext={() => setStep(6)}
            />
          )}

          {step === 6 && <StepPredict status={status} onError={(m) => showToast('err', m)} />}
        </main>
      </div>

      {toast && (
        <div
          role={toast.kind === 'err' ? 'alert' : 'status'}
          aria-live="polite"
          class={`fixed bottom-5 right-5 left-4 sm:left-auto z-50 max-w-md glass-plate-strong rounded-md px-4 py-3 flex items-start justify-between gap-4 border-l-2 ${
            toast.kind === 'err' ? 'border-l-[var(--status-err)]' : 'border-l-[var(--status-ok)]'
          }`}
        >
          <div class="flex flex-col gap-0.5 min-w-0">
            <span
              class={`font-mono-data text-[10px] uppercase tracking-wider font-semibold ${
                toast.kind === 'err' ? 'text-[var(--status-err)]' : 'text-[var(--status-ok)]'
              }`}
            >
              {toast.kind === 'err' ? 'ERREUR' : 'SUCCÈS'}
            </span>
            <span class="text-xs font-mono-data text-[var(--ink-primary)] break-words">{toast.text}</span>
          </div>
          <button
            type="button"
            onClick={() => setToast(null)}
            class="font-mono-data text-xs text-[var(--ink-muted)] hover:text-[var(--ink-primary)] cursor-pointer shrink-0"
          >
            FERMER
          </button>
        </div>
      )}
    </div>
  );
}
