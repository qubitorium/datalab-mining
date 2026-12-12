import { useEffect, useRef, useState } from 'preact/hooks';
import { apiFetch } from './api';
import type { EdaOverview, PipelineStatus, SampleDataset } from './types';

interface Props {
  samples: SampleDataset[];
  overview: EdaOverview | null;
  status: PipelineStatus | null;
  onLoaded: (overview: EdaOverview, status: PipelineStatus, msg: string) => void;
  onUpdated: (overview: EdaOverview, status: PipelineStatus, msg: string) => void;
  onError: (err: string) => void;
  onNext: () => void;
}

export function StepImport({ samples, overview, status, onLoaded, onUpdated, onError, onNext }: Props) {
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [hasHeader, setHasHeader] = useState<'auto' | 'yes' | 'no'>('auto');
  const [showRename, setShowRename] = useState(false);
  const [renameMap, setRenameMap] = useState<Record<string, string>>({});
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!overview) return;
    const initial: Record<string, string> = {};
    overview.columns.forEach((c) => {
      initial[c.name] = c.name;
    });
    setRenameMap(initial);
    // Automatically expand rename drawer if columns were auto-generated (headerless file)
    if (overview.load_meta && (overview.load_meta as any).has_header === false) {
      setShowRename(true);
    }
  }, [overview?.dataset_name, overview?.columns.map((c) => c.name).join(',')]);

  async function handleFile(file: File) {
    setLoading(true);
    try {
      const form = new FormData();
      form.append('file', file);
      form.append('has_header', hasHeader);
      const res = await apiFetch<{ message: string; overview: EdaOverview; status: PipelineStatus }>(
        '/api/dataset/upload',
        { method: 'POST', body: form }
      );
      // If headerless file, stay on step 1 or let user see warnings/rename immediately if desired;
      // keeping smooth flow: if headerless, stay on step 1 so they can rename right away, else jump to step 2.
      if ((res.overview.load_meta as any)?.has_header === false) {
        onUpdated(res.overview, res.status, res.message);
        const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        window.scrollTo({ top: 0, behavior: reduced ? 'auto' : 'smooth' });
      } else {
        onLoaded(res.overview, res.status, res.message);
      }
    } catch (e: any) {
      onError(e.message || "Échec de l'importation.");
    } finally {
      setLoading(false);
    }
  }

  async function handleSample(sampleId: string) {
    setLoading(true);
    try {
      const res = await apiFetch<{ message: string; overview: EdaOverview; status: PipelineStatus }>(
        '/api/dataset/load-sample',
        { method: 'POST', body: JSON.stringify({ sample_id: sampleId }) }
      );
      onLoaded(res.overview, res.status, res.message);
    } catch (e: any) {
      onError(e.message || 'Impossible de charger ce jeu de données.');
    } finally {
      setLoading(false);
    }
  }

  async function submitRename(e: Event) {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await apiFetch<{ message: string; overview: EdaOverview; status: PipelineStatus }>(
        '/api/preprocess/rename-columns',
        { method: 'POST', body: JSON.stringify({ mapping: renameMap }) }
      );
      onUpdated(res.overview, res.status, res.message);
      setShowRename(false);
    } catch (err: any) {
      onError(err.message || 'Impossible de renommer les colonnes.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div class="flex flex-col gap-6">
      <div class="flex flex-wrap items-end justify-between gap-4 border-b border-[var(--border-hairline)] pb-4">
        <div>
          <span class="font-mono-data text-[11px] uppercase tracking-[0.14em] text-[var(--accent)]">
            01 / IMPORTATION UNIVERSELLE DES DONNÉES
          </span>
          <h2 class="font-display text-2xl sm:text-3xl font-extrabold tracking-tight text-[var(--ink-primary)] mt-1">
            Charger un jeu de données brut
          </h2>
          <p class="text-sm text-[var(--ink-secondary)] mt-1 max-w-3xl">
            Analyseur universel : CSV, Excel mono-feuille (.xlsx), ARFF, TXT / DATA / TSV (virgule, point-virgule,
            tabulation, espaces), JSON et archives ZIP (ex : fichiers UCI sans en-tête).
          </p>
        </div>

        {overview && (
          <button type="button" onClick={onNext} class="dl-btn-primary">
            Passer à 02 / Visualisation &rarr;
          </button>
        )}
      </div>

      {/* Active import diagnostics */}
      {overview && (
        <div class="glass-plate rounded-lg p-5 flex flex-col gap-4 border-l-2 border-l-[var(--status-ok)]">
          <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-hairline)] pb-3">
            <div>
              <span class="font-mono-data text-[11px] uppercase tracking-wider text-[var(--status-ok)]">
                FICHIER VALIDÉ &amp; EN MÉMOIRE
              </span>
              <h3 class="font-display text-lg font-bold text-[var(--ink-primary)]">
                {overview.dataset_name} ({overview.dataset_format})
              </h3>
            </div>
            <div class="flex flex-wrap gap-2">
              {!status?.split_locked && (
                <button
                  type="button"
                  onClick={() => setShowRename((v) => !v)}
                  class="dl-btn-ghost"
                >
                  {showRename ? 'Masquer renommage' : 'Renommer les colonnes'}
                </button>
              )}
              <button type="button" onClick={onNext} class="dl-btn-primary">
                Explorer le dataset &rarr;
              </button>
            </div>
          </div>

          <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 font-mono-data tabular-nums">
            <div class="recessed-plate rounded p-3">
              <span class="text-[10px] text-[var(--ink-muted)] block">DIMENSIONS</span>
              <span class="text-lg font-semibold text-[var(--ink-primary)]">
                {overview.shape[0]} × {overview.shape[1]}
              </span>
            </div>
            <div class="recessed-plate rounded p-3">
              <span class="text-[10px] text-[var(--ink-muted)] block">VALEURS MANQUANTES</span>
              <span class="text-lg font-semibold text-[var(--ink-primary)]">{overview.total_missing}</span>
            </div>
            <div class="recessed-plate rounded p-3">
              <span class="text-[10px] text-[var(--ink-muted)] block">DOUBLONS EXACTS</span>
              <span class="text-lg font-semibold text-[var(--ink-primary)]">{overview.duplicate_count}</span>
            </div>
            <div class="recessed-plate rounded p-3">
              <span class="text-[10px] text-[var(--ink-muted)] block">EMPREINTE RAM</span>
              <span class="text-lg font-semibold text-[var(--ink-primary)]">{overview.memory_kb} Ko</span>
            </div>
          </div>

          {showRename && !status?.split_locked && (
            <form onSubmit={submitRename} class="recessed-plate rounded-md p-4 flex flex-col gap-3 border border-[var(--accent-border)]">
              <div class="flex items-center justify-between">
                <span class="font-mono-data text-xs font-semibold uppercase text-[var(--accent)]">
                  Renommer les colonnes (utile pour fichiers sans en-tête comme iris.data)
                </span>
                <button type="submit" disabled={loading} class="dl-btn-primary !py-1.5 !px-3">
                  Enregistrer les noms
                </button>
              </div>
              <div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-2.5">
                {overview.columns.map((c) => (
                  <label key={c.name} class="flex flex-col gap-1 text-[11px] font-mono-data">
                    <span class="text-[var(--ink-muted)] truncate">
                      {c.name} ({c.sample_values[0] ?? '—'})
                    </span>
                    <input
                      type="text"
                      value={renameMap[c.name] ?? c.name}
                      onInput={(e) =>
                        setRenameMap((prev) => ({ ...prev, [c.name]: (e.target as HTMLInputElement).value }))
                      }
                      class="dl-input !py-1.5 text-xs"
                    />
                  </label>
                ))}
              </div>
            </form>
          )}

          {overview.load_meta?.warnings && overview.load_meta.warnings.length > 0 && (
            <div class="recessed-plate rounded p-3 border-l-2 border-l-[var(--status-info)] text-xs text-[var(--ink-secondary)] flex flex-col gap-1">
              {overview.load_meta.warnings.map((w, i) => (
                <div key={i} class="font-mono-data">{w}</div>
              ))}
            </div>
          )}

          {overview.traps.length > 0 && (
            <div class="flex flex-col gap-2">
              <span class="font-mono-data text-[11px] uppercase tracking-wider text-[var(--status-warn)]">
                ANOMALIES / PIÈGES DÉTECTÉS AUTOMATIQUEMENT ({overview.traps.length})
              </span>
              <div class="grid grid-cols-1 md:grid-cols-2 gap-2">
                {overview.traps.map((t, i) => (
                  <div
                    key={i}
                    class="recessed-plate rounded p-2.5 text-xs border-l-2 border-l-[var(--status-warn)] text-[var(--ink-primary)]"
                  >
                    {t.message}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Header detection option + Dropzone */}
      <div class="flex flex-col gap-3">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div class="flex items-center gap-2 font-mono-data text-xs">
            <span class="text-[var(--ink-secondary)]">En-tête (1ère ligne) :</span>
            {([
              { id: 'auto', label: 'Détection Auto' },
              { id: 'yes', label: 'Oui (noms de colonnes)' },
              { id: 'no', label: 'Non (sans en-tête)' },
            ] as const).map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => setHasHeader(opt.id)}
                class={`px-2.5 py-1 rounded border cursor-pointer transition-colors ${
                  hasHeader === opt.id
                    ? 'bg-[var(--accent)] text-[var(--accent-ink)] border-[var(--accent)] font-semibold'
                    : 'glass-plate text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
          <span class="font-mono-data text-[11px] text-[var(--ink-muted)]">
            Utile pour les fichiers UCI .data / .txt sans titres de colonnes
          </span>
        </div>

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            const f = e.dataTransfer?.files?.[0];
            if (f) handleFile(f);
          }}
          onClick={() => inputRef.current?.click()}
          class={`glass-plate rounded-lg ${overview ? 'p-5 sm:p-6' : 'p-8 sm:p-10'} text-center cursor-pointer transition-colors border ${
            dragging
              ? 'border-[var(--accent)] bg-[var(--accent-soft)]'
              : 'border-dashed border-[var(--border-strong)] hover:border-[var(--accent)]'
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            accept=".csv,.xlsx,.xlsm,.arff,.txt,.data,.dat,.tsv,.tab,.json,.jsonl,.zip"
            class="hidden"
            onChange={(e) => {
              const input = e.target as HTMLInputElement;
              const f = input.files?.[0];
              if (f) handleFile(f);
              input.value = '';
            }}
          />
          <div class="max-w-xl mx-auto flex flex-col items-center gap-3">
            <div class="font-mono-data text-xs uppercase tracking-widest px-3 py-1 rounded border border-[var(--border-hairline)] bg-[var(--bg-recessed)] text-[var(--ink-secondary)]">
              .CSV &nbsp;|&nbsp; .XLSX (1 FEUILLE) &nbsp;|&nbsp; .ARFF &nbsp;|&nbsp; .TXT / .DATA / .TSV &nbsp;|&nbsp; .JSON &nbsp;|&nbsp; .ZIP
            </div>
            <p class="font-display text-lg font-bold text-[var(--ink-primary)]">
              {loading
                ? 'Analyse, détection du séparateur et validation en cours...'
                : overview
                  ? 'Remplacer le fichier : glissez-déposez ici ou cliquez pour parcourir'
                  : 'Glissez-déposez un fichier ici ou cliquez pour parcourir'}
            </p>
            <p class="text-xs text-[var(--ink-secondary)]">
              Détection automatique : séparateur (, ; TAB | espaces), encodage (UTF-8 / Latin-1), absence d'en-tête,
              ARFF renommé en .txt, extraction d'archive .zip et rejet des Excel multi-feuilles.
            </p>
          </div>
        </div>
      </div>

      {/* Sample datasets */}
      <div class="flex flex-col gap-3">
        <div class="flex items-baseline justify-between">
          <span class="font-mono-data text-xs uppercase tracking-[0.12em] text-[var(--ink-secondary)]">
            JEUX D'ESSAI DU COURS (1 CLIC)
          </span>
          <span class="font-mono-data text-[11px] text-[var(--ink-muted)]">
            {samples.length} jeux disponibles
          </span>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
          {samples.map((s) => {
            const active = overview?.dataset_name === s.filename;
            return (
              <button
                key={s.id}
                type="button"
                disabled={loading}
                onClick={() => handleSample(s.id)}
                class={`glass-plate rounded-lg p-4 text-left flex flex-col justify-between gap-3 transition-colors cursor-pointer ${
                  active ? 'border-[var(--accent)] ring-1 ring-[var(--accent)]' : 'hover:border-[var(--border-strong)]'
                }`}
              >
                <div class="flex flex-col gap-1.5">
                  <div class="flex items-center justify-between gap-2 font-mono-data text-[11px]">
                    <span class="px-1.5 py-0.5 rounded bg-[var(--bg-recessed)] border border-[var(--border-hairline)] text-[var(--accent)]">
                      {s.format}
                    </span>
                    {s.size_kb != null && (
                      <span class="text-[var(--ink-muted)] tabular-nums">{s.size_kb} Ko</span>
                    )}
                  </div>
                  <h3 class="font-display text-sm font-bold text-[var(--ink-primary)] mt-1">{s.title}</h3>
                  <p class="text-xs text-[var(--ink-secondary)] leading-relaxed">{s.description}</p>
                </div>

                <div class="pt-2 border-t border-[var(--border-hairline)] flex items-center justify-between font-mono-data text-[11px]">
                  <span class="text-[var(--ink-muted)] truncate">{s.filename}</span>
                  <span class="text-[var(--ink-primary)] font-semibold">{active ? 'ACTIF' : 'CHARGER'}</span>
                </div>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
