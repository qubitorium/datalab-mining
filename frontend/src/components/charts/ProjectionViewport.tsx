import { useEffect, useRef, useState } from 'preact/hooks';
import { apiFetch } from '../studio/api';
import type { ProjectionData } from '../studio/types';

interface Props {
  modelKey: string;
  modelName: string;
  revision?: string;
}

function getThemeColors() {
  const cs = getComputedStyle(document.documentElement);
  const isLight = document.documentElement.getAttribute('data-theme') === 'light';
  const get = (v: string, fb: string) => cs.getPropertyValue(v).trim() || fb;
  return {
    isLight,
    bg: get('--bg-recessed', isLight ? '#E9EEF4' : '#0E1210'),
    ink: get('--ink-primary', isLight ? '#0A192F' : '#F4F2EC'),
    muted: get('--ink-muted', isLight ? '#7B8C9E' : '#5C6761'),
    border: get('--border-hairline', isLight ? '#D5DDE6' : '#222B26'),
    borderStrong: get('--border-strong', isLight ? '#B4C1D0' : '#324038'),
    err: get('--status-err', isLight ? '#DC2626' : '#E05252'),
    series: [
      get('--series-1', isLight ? '#1D5BFF' : '#C8F169'),
      get('--series-2', isLight ? '#0D9488' : '#56B4E9'),
      get('--series-3', isLight ? '#D97706' : '#E69F00'),
      get('--series-4', isLight ? '#DC2626' : '#E05252'),
      isLight ? '#0284C7' : '#5FD38D',
      isLight ? '#B45309' : '#F2B880',
      isLight ? '#475569' : '#A6B5AC',
      isLight ? '#0F766E' : '#7EC8E3',
    ],
  };
}

function hexToRgba(hex: string, alpha: number): string {
  const clean = hex.replace('#', '').trim();
  if (clean.length === 3) {
    const r = parseInt(clean[0] + clean[0], 16);
    const g = parseInt(clean[1] + clean[1], 16);
    const b = parseInt(clean[2] + clean[2], 16);
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
  }
  if (clean.length === 6) {
    const r = parseInt(clean.slice(0, 2), 16);
    const g = parseInt(clean.slice(2, 4), 16);
    const b = parseInt(clean.slice(4, 6), 16);
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
  }
  return hex;
}

export function ProjectionViewport({ modelKey, modelName, revision }: Props) {
  const [data, setData] = useState<ProjectionData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [view, setView] = useState<'2d' | '3d'>('2d');
  const [showTrain, setShowTrain] = useState(true);
  const [colorMode, setColorMode] = useState<'true' | 'pred' | 'errors'>('pred');
  const [autoRotate, setAutoRotate] = useState(false);
  const [themeTick, setThemeTick] = useState(0);
  const [canvasWidth, setCanvasWidth] = useState(640);

  const [hovered, setHovered] = useState<{
    sx: number;
    sy: number;
    trueLabel: string;
    predLabel?: string;
    correct?: boolean;
    confidence?: number;
    coords: string;
    split: 'Test' | 'Train';
  } | null>(null);

  const containerRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const render3DRef = useRef<(() => void) | null>(null);
  const camRef = useRef({ yaw: 0.68, pitch: 0.42, zoom: 1.05, dragging: false, lastX: 0, lastY: 0 });

  useEffect(() => {
    const obs = new MutationObserver(() => setThemeTick((t) => t + 1));
    obs.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    return () => obs.disconnect();
  }, []);

  // Re-render crisply whenever the viewport container resizes
  useEffect(() => {
    const el = containerRef.current;
    if (!el || typeof ResizeObserver === 'undefined') return;
    const ro = new ResizeObserver((entries) => {
      const nextW = Math.round(entries[0]?.contentRect?.width || 0);
      if (nextW >= 240) {
        setCanvasWidth(nextW);
      }
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, [Boolean(data), loading, error]);

  useEffect(() => {
    if (!modelKey) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    setHovered(null);
    apiFetch<ProjectionData>('/api/models/projection', {
      method: 'POST',
      body: JSON.stringify({ model_key: modelKey, grid_res: 60 }),
    })
      .then((res) => {
        if (!cancelled) {
          setData(res);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err.message || 'Projection impossible.');
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [modelKey, modelName, revision]);

  // 2D Render
  useEffect(() => {
    if (view !== '2d' || loading || error || !data || !canvasRef.current) return;
    const canvas = canvasRef.current;
    const dpr = window.devicePixelRatio || 1;
    const rect = canvas.getBoundingClientRect();
    const w = Math.max(320, Math.round(rect.width || canvasWidth || 640));
    const h = 420;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const pal = getThemeColors();
    const padL = 56;
    const padR = 20;
    const padT = 18;
    const padB = 42;
    const innerW = w - padL - padR;
    const innerH = h - padT - padB;

    ctx.fillStyle = pal.bg;
    ctx.fillRect(0, 0, w, h);

    const { res, x_min, x_max, y_min, y_max, cells, confidences } = data.grid;
    const xSpan = x_max - x_min || 1;
    const ySpan = y_max - y_min || 1;
    const mapX = (vx: number) => padL + ((vx - x_min) / xSpan) * innerW;
    const mapY = (vy: number) => padT + innerH - ((vy - y_min) / ySpan) * innerH;

    // 1. Decision Boundary Region Cells
    const cw = innerW / res;
    const ch = innerH / res;
    for (let gy = 0; gy < res; gy++) {
      for (let gx = 0; gx < res; gx++) {
        const idx = gy * res + gx;
        const clsIdx = cells[idx] ?? 0;
        const conf = confidences[idx] ?? 0.6;
        const color = pal.series[clsIdx % pal.series.length];
        const alpha = (pal.isLight ? 0.11 : 0.12) + Math.max(0, conf - 0.33) * 0.24;

        const x0 = Math.round(padL + gx * cw);
        const x1 = Math.round(padL + (gx + 1) * cw);
        const y0 = Math.round(padT + (res - 1 - gy) * ch);
        const y1 = Math.round(padT + (res - gy) * ch);
        ctx.fillStyle = hexToRgba(color, Math.min(0.36, alpha));
        ctx.fillRect(x0, y0, x1 - x0, y1 - y0);

        // Crisp contour edges where neighboring cell class changes
        ctx.strokeStyle = hexToRgba(pal.ink, pal.isLight ? 0.24 : 0.22);
        ctx.lineWidth = 1;
        if (gx + 1 < res && cells[gy * res + gx + 1] !== clsIdx) {
          ctx.beginPath();
          ctx.moveTo(x1, y0);
          ctx.lineTo(x1, y1);
          ctx.stroke();
        }
        if (gy + 1 < res && cells[(gy + 1) * res + gx] !== clsIdx) {
          ctx.beginPath();
          ctx.moveTo(x0, y0);
          ctx.lineTo(x1, y0);
          ctx.stroke();
        }
      }
    }

    // 2. Subtle Origin Crosshairs & Drafting Frame + Numeric Ticks
    ctx.save();
    ctx.strokeStyle = hexToRgba(pal.ink, pal.isLight ? 0.15 : 0.14);
    ctx.lineWidth = 0.8;
    ctx.setLineDash([4, 4]);
    if (x_min < 0 && x_max > 0) {
      const zx = mapX(0);
      ctx.beginPath();
      ctx.moveTo(zx, padT);
      ctx.lineTo(zx, padT + innerH);
      ctx.stroke();
    }
    if (y_min < 0 && y_max > 0) {
      const zy = mapY(0);
      ctx.beginPath();
      ctx.moveTo(padL, zy);
      ctx.lineTo(padL + innerW, zy);
      ctx.stroke();
    }
    ctx.restore();

    ctx.strokeStyle = pal.borderStrong;
    ctx.lineWidth = 1;
    ctx.strokeRect(padL, padT, innerW, innerH);

    // Axis ticks (5 ticks each)
    ctx.font = '9.5px "IBM Plex Mono", monospace';
    ctx.fillStyle = pal.muted;
    const tickCount = 4;
    for (let i = 0; i <= tickCount; i++) {
      const frac = i / tickCount;
      const vx = x_min + frac * xSpan;
      const tx = padL + frac * innerW;
      ctx.beginPath();
      ctx.moveTo(tx, padT + innerH);
      ctx.lineTo(tx, padT + innerH + 4);
      ctx.strokeStyle = pal.borderStrong;
      ctx.stroke();
      ctx.textAlign = i === 0 ? 'left' : i === tickCount ? 'right' : 'center';
      ctx.fillText(vx.toFixed(1), tx, padT + innerH + 15);

      const vy = y_min + frac * ySpan;
      const ty = padT + innerH - frac * innerH;
      ctx.beginPath();
      ctx.moveTo(padL - 4, ty);
      ctx.lineTo(padL, ty);
      ctx.stroke();
      ctx.textAlign = 'right';
      ctx.fillText(vy.toFixed(1), padL - 7, ty + 3);
    }

    ctx.font = '10px "IBM Plex Mono", monospace';
    ctx.fillStyle = pal.muted;
    ctx.textAlign = 'center';
    ctx.fillText(`PC1 (${data.explained_variance[0]}% variance)`, padL + innerW / 2, h - 8);
    ctx.save();
    ctx.translate(14, padT + innerH / 2);
    ctx.rotate(-Math.PI / 2);
    ctx.fillText(`PC2 (${data.explained_variance[1]}% variance)`, 0, 0);
    ctx.restore();

    // 3. Train Points (subtle)
    if (showTrain) {
      for (const pt of data.points_train) {
        const px = mapX(pt.x);
        const py = mapY(pt.y);
        const c = pal.series[pt.true_idx % pal.series.length];
        ctx.beginPath();
        ctx.arc(px, py, 2.5, 0, Math.PI * 2);
        ctx.fillStyle = hexToRgba(c, pal.isLight ? 0.42 : 0.38);
        ctx.fill();
      }
    }

    // 4. Test Points (crisp markers + error rings)
    for (const pt of data.points_test) {
      const px = mapX(pt.x);
      const py = mapY(pt.y);
      const colIdx = colorMode === 'true' ? pt.true_idx : pt.pred_idx;
      const c = colorMode === 'errors' ? (pt.correct ? pal.muted : pal.err) : pal.series[colIdx % pal.series.length];

      ctx.beginPath();
      ctx.arc(px, py, pt.correct ? 4.4 : 5.4, 0, Math.PI * 2);
      ctx.fillStyle = c;
      ctx.fill();
      ctx.lineWidth = pt.correct ? 1.1 : 2;
      ctx.strokeStyle = pt.correct ? pal.bg : pal.err;
      ctx.stroke();

      if (!pt.correct) {
        ctx.beginPath();
        ctx.arc(px, py, 8.4, 0, Math.PI * 2);
        ctx.strokeStyle = hexToRgba(pal.err, 0.75);
        ctx.lineWidth = 1.25;
        ctx.stroke();
      }
    }
  }, [view, loading, error, data, showTrain, colorMode, themeTick, canvasWidth]);

  // 3D PCA Orbit Render
  useEffect(() => {
    if (view !== '3d' || loading || error || !data || !canvasRef.current) {
      render3DRef.current = null;
      return;
    }
    let rafId = 0;

    // Precompute normalization scale once per dataset
    const allPts = [...data.points_train, ...data.points_test];
    const maxAbs = Math.max(
      1e-6,
      ...allPts.map((p) => Math.max(Math.abs(p.x), Math.abs(p.y), Math.abs(p.z)))
    );

    const render3D = () => {
      const canvas = canvasRef.current;
      if (!canvas) return;
      const dpr = window.devicePixelRatio || 1;
      const rect = canvas.getBoundingClientRect();
      const w = Math.max(320, Math.round(rect.width || canvasWidth || 640));
      const h = 420;
      const targetW = Math.round(w * dpr);
      const targetH = Math.round(h * dpr);
      if (canvas.width !== targetW || canvas.height !== targetH) {
        canvas.width = targetW;
        canvas.height = targetH;
      }
      const ctx = canvas.getContext('2d');
      if (!ctx) return;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      const pal = getThemeColors();
      ctx.fillStyle = pal.bg;
      ctx.fillRect(0, 0, w, h);

      const { yaw, pitch, zoom } = camRef.current;
      const cosY = Math.cos(yaw);
      const sinY = Math.sin(yaw);
      const cosP = Math.cos(pitch);
      const sinP = Math.sin(pitch);

      const project = (nx: number, ny: number, nz: number) => {
        const x1 = nx * cosY - nz * sinY;
        const z1 = nx * sinY + nz * cosY;
        const y2 = ny * cosP - z1 * sinP;
        const z2 = ny * sinP + z1 * cosP;
        const fov = 3.2;
        const scale = (Math.min(w, h) * 0.36 * zoom) / (fov + z2);
        return {
          sx: w / 2 + x1 * scale * fov,
          sy: h / 2 - y2 * scale * fov,
          depth: z2,
          scale,
        };
      };

      // Wireframe Bounding Cube [-1, 1]^3
      const corners = [
        [-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
        [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1],
      ];
      const edges = [
        [0, 1], [1, 2], [2, 3], [3, 0],
        [4, 5], [5, 6], [6, 7], [7, 4],
        [0, 4], [1, 5], [2, 6], [3, 7],
      ];
      const pCorners = corners.map(([x, y, z]) => project(x, y, z));
      ctx.strokeStyle = pal.borderStrong;
      ctx.lineWidth = 0.85;
      for (const [a, b] of edges) {
        ctx.beginPath();
        ctx.moveTo(pCorners[a].sx, pCorners[a].sy);
        ctx.lineTo(pCorners[b].sx, pCorners[b].sy);
        ctx.stroke();
      }

      // Principal Axis Crosshairs + Labels
      const axes: { vec: [number, number, number]; label: string }[] = [
        { vec: [1.18, 0, 0], label: `PC1 (${data.explained_variance[0]}%)` },
        { vec: [0, 1.18, 0], label: `PC2 (${data.explained_variance[1]}%)` },
        { vec: [0, 0, 1.18], label: `PC3 (${data.explained_variance[2]}%)` },
      ];
      const origin = project(0, 0, 0);
      ctx.font = '10px "IBM Plex Mono", monospace';
      for (const ax of axes) {
        const end = project(...ax.vec);
        ctx.beginPath();
        ctx.moveTo(origin.sx, origin.sy);
        ctx.lineTo(end.sx, end.sy);
        ctx.strokeStyle = hexToRgba(pal.ink, 0.25);
        ctx.setLineDash([3, 3]);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.fillStyle = pal.ink;
        ctx.textAlign = 'center';
        ctx.fillText(ax.label, end.sx, end.sy - 4);
      }

      type DrawPt = {
        sx: number;
        sy: number;
        depth: number;
        r: number;
        color: string;
        alpha: number;
        ring?: boolean;
      };
      const drawList: DrawPt[] = [];

      if (showTrain) {
        for (const pt of data.points_train) {
          const pr = project(pt.x / maxAbs, pt.y / maxAbs, pt.z / maxAbs);
          const c = pal.series[pt.true_idx % pal.series.length];
          drawList.push({
            sx: pr.sx,
            sy: pr.sy,
            depth: pr.depth,
            r: Math.max(1.8, 2.5 - pr.depth * 0.4),
            color: c,
            alpha: Math.max(0.16, 0.4 - pr.depth * 0.12),
          });
        }
      }

      for (const pt of data.points_test) {
        const pr = project(pt.x / maxAbs, pt.y / maxAbs, pt.z / maxAbs);
        const colIdx = colorMode === 'true' ? pt.true_idx : pt.pred_idx;
        const c = colorMode === 'errors' ? (pt.correct ? pal.muted : pal.err) : pal.series[colIdx % pal.series.length];
        drawList.push({
          sx: pr.sx,
          sy: pr.sy,
          depth: pr.depth,
          r: Math.max(3.0, (pt.correct ? 4.6 : 5.6) - pr.depth * 0.8),
          color: c,
          alpha: Math.max(0.48, 0.96 - pr.depth * 0.2),
          ring: !pt.correct,
        });
      }

      drawList.sort((a, b) => b.depth - a.depth);

      for (const d of drawList) {
        ctx.beginPath();
        ctx.arc(d.sx, d.sy, d.r, 0, Math.PI * 2);
        ctx.fillStyle = hexToRgba(d.color, d.alpha);
        ctx.fill();
        if (d.ring) {
          ctx.lineWidth = 1.6;
          ctx.strokeStyle = pal.err;
          ctx.stroke();
        }
      }

      if (autoRotate && !camRef.current.dragging) {
        camRef.current.yaw += 0.0055;
        rafId = requestAnimationFrame(render3D);
      }
    };

    render3DRef.current = render3D;
    render3D();
    return () => {
      render3DRef.current = null;
      if (rafId) cancelAnimationFrame(rafId);
    };
  }, [view, loading, error, data, showTrain, colorMode, autoRotate, themeTick, canvasWidth]);

  // Pointer & wheel handlers for 2D hover & 3D orbit
  function onPointerDown(e: PointerEvent) {
    if (view !== '3d' || !canvasRef.current) return;
    canvasRef.current.setPointerCapture(e.pointerId);
    camRef.current.dragging = true;
    camRef.current.lastX = e.clientX;
    camRef.current.lastY = e.clientY;
  }

  function onPointerMove(e: PointerEvent) {
    if (!canvasRef.current || !data) return;
    if (view === '3d') {
      if (!camRef.current.dragging) return;
      const dx = e.clientX - camRef.current.lastX;
      const dy = e.clientY - camRef.current.lastY;
      camRef.current.lastX = e.clientX;
      camRef.current.lastY = e.clientY;
      camRef.current.yaw += dx * 0.008;
      camRef.current.pitch = Math.max(-1.4, Math.min(1.4, camRef.current.pitch + dy * 0.008));
      render3DRef.current?.();
      return;
    }

    // 2D hover inspection (Test points first, then Train points if visible)
    const rect = canvasRef.current.getBoundingClientRect();
    const mx = e.clientX - rect.left;
    const my = e.clientY - rect.top;
    const w = rect.width;
    const h = 420;
    const padL = 56;
    const padR = 20;
    const padT = 18;
    const padB = 42;
    const innerW = w - padL - padR;
    const innerH = h - padT - padB;
    const { x_min, x_max, y_min, y_max } = data.grid;
    const mapX = (vx: number) => padL + ((vx - x_min) / (x_max - x_min || 1)) * innerW;
    const mapY = (vy: number) => padT + innerH - ((vy - y_min) / (y_max - y_min || 1)) * innerH;

    let bestDist = 169; // 13px radius^2
    let match: typeof hovered = null;
    for (const pt of data.points_test) {
      const px = mapX(pt.x);
      const py = mapY(pt.y);
      const d2 = (mx - px) ** 2 + (my - py) ** 2;
      if (d2 < bestDist) {
        bestDist = d2;
        match = {
          sx: px,
          sy: py,
          trueLabel: pt.true_label,
          predLabel: pt.pred_label,
          correct: pt.correct,
          confidence: pt.confidence,
          coords: `(${pt.x.toFixed(2)}, ${pt.y.toFixed(2)})`,
          split: 'Test',
        };
      }
    }

    if (!match && showTrain) {
      let bestTrainDist = 81; // 9px radius^2
      for (const pt of data.points_train) {
        const px = mapX(pt.x);
        const py = mapY(pt.y);
        const d2 = (mx - px) ** 2 + (my - py) ** 2;
        if (d2 < bestTrainDist) {
          bestTrainDist = d2;
          match = {
            sx: px,
            sy: py,
            trueLabel: pt.true_label,
            coords: `(${pt.x.toFixed(2)}, ${pt.y.toFixed(2)})`,
            split: 'Train',
          };
        }
      }
    }
    setHovered(match);
  }

  function onPointerUp(e: PointerEvent) {
    if (view !== '3d' || !canvasRef.current) return;
    camRef.current.dragging = false;
    try {
      canvasRef.current.releasePointerCapture(e.pointerId);
    } catch {}
    if (autoRotate) {
      setThemeTick((t) => t + 1);
    }
  }

  function onWheel(e: WheelEvent) {
    if (view !== '3d') return;
    e.preventDefault();
    camRef.current.zoom = Math.max(0.55, Math.min(2.4, camRef.current.zoom - e.deltaY * 0.001));
    render3DRef.current?.();
  }

  const totalVar3d = data ? (data.explained_variance[0] + data.explained_variance[1] + data.explained_variance[2]).toFixed(1) : '0';
  const legendPal = typeof document !== 'undefined' ? getThemeColors().series : ['var(--series-1)', 'var(--series-2)', 'var(--series-3)', 'var(--series-4)'];
  const maxTooltipLeft = Math.max(12, canvasWidth - 280);

  return (
    <div class="glass-plate rounded-lg p-5 flex flex-col gap-4">
      <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-hairline)] pb-3">
        <div>
          <span class="font-mono-data text-[10px] uppercase tracking-widest text-[var(--accent)]">
            ESPACE LATENT ACP (FIT SUR TRAIN UNIQUEMENT)
          </span>
          <h3 class="font-display text-base font-bold text-[var(--ink-primary)] mt-0.5">
            Frontières de décision 2D &amp; Espace 3D — {modelName}
          </h3>
          {data && (
            <p class="font-mono-data text-[11px] text-[var(--ink-secondary)] mt-0.5 tabular-nums">
              Variance expliquée : PC1 {data.explained_variance[0]}% | PC2 {data.explained_variance[1]}% | PC3{' '}
              {data.explained_variance[2]}% (Total 3D : {totalVar3d}%)
            </p>
          )}
        </div>

        <div class="flex flex-wrap items-center gap-2 font-mono-data text-xs">
          <div class="inline-flex rounded border border-[var(--border-hairline)] p-0.5 bg-[var(--bg-recessed)]">
            <button
              type="button"
              onClick={() => setView('2d')}
              class={`px-3 py-1 rounded cursor-pointer ${
                view === '2d' ? 'bg-[var(--accent)] text-[var(--accent-ink)] font-semibold' : 'text-[var(--ink-secondary)]'
              }`}
            >
              Frontières 2D
            </button>
            <button
              type="button"
              onClick={() => {
                setHovered(null);
                setView('3d');
              }}
              class={`px-3 py-1 rounded cursor-pointer ${
                view === '3d' ? 'bg-[var(--accent)] text-[var(--accent-ink)] font-semibold' : 'text-[var(--ink-secondary)]'
              }`}
            >
              Orbite 3D
            </button>
          </div>

          <select
            value={colorMode}
            onChange={(e) => setColorMode((e.target as HTMLSelectElement).value as any)}
            class="dl-select !py-1 text-xs"
          >
            <option value="pred">Couleur : Prédictions</option>
            <option value="true">Couleur : Classes réelles</option>
            <option value="errors">Mettre en évidence les erreurs</option>
          </select>

          <button
            type="button"
            onClick={() => setShowTrain((s) => !s)}
            class={`dl-btn-ghost !py-1 !px-2.5 !text-[11px] ${showTrain ? 'border-[var(--accent)] text-[var(--ink-primary)]' : ''}`}
          >
            {showTrain ? 'Train : Visible' : 'Train : Masqué'}
          </button>

          {view === '3d' && (
            <>
              <button
                type="button"
                onClick={() => setAutoRotate((a) => !a)}
                class={`dl-btn-ghost !py-1 !px-2.5 !text-[11px] ${autoRotate ? 'border-[var(--accent)] text-[var(--accent)]' : ''}`}
              >
                {autoRotate ? 'Rotation : ON' : 'Rotation : OFF'}
              </button>
              <button
                type="button"
                onClick={() => {
                  camRef.current = { yaw: 0.68, pitch: 0.42, zoom: 1.05, dragging: false, lastX: 0, lastY: 0 };
                  render3DRef.current?.();
                }}
                class="dl-btn-ghost !py-1 !px-2.5 !text-[11px]"
              >
                Réinit. caméra
              </button>
            </>
          )}
        </div>
      </div>

      {loading && (
        <div class="recessed-plate rounded-md h-[420px] flex items-center justify-center font-mono-data text-xs text-[var(--ink-secondary)]">
          Calcul de la projection ACP et des frontières de décision...
        </div>
      )}

      {error && !loading && (
        <div class="recessed-plate rounded-md p-6 text-xs font-mono-data text-[var(--status-warn)]">
          {error}
        </div>
      )}

      {data && !loading && !error && (
        <div ref={containerRef} class="relative rounded-md overflow-hidden border border-[var(--border-hairline)]">
          <canvas
            ref={canvasRef}
            onPointerDown={onPointerDown as any}
            onPointerMove={onPointerMove as any}
            onPointerUp={onPointerUp as any}
            onPointerLeave={() => setHovered(null)}
            onWheel={onWheel as any}
            class={`w-full h-[420px] block ${view === '3d' ? 'cursor-grab active:cursor-grabbing touch-none' : 'cursor-crosshair'}`}
          />

          {view === '3d' && (
            <div class="pointer-events-none absolute bottom-3 left-3 px-2.5 py-1 rounded bg-[var(--bg-elevated)]/85 border border-[var(--border-hairline)] font-mono-data text-[10px] text-[var(--ink-secondary)]">
              Glisser pour pivoter l'espace 3D &bull; Molette pour zoomer
            </div>
          )}

          {hovered && view === '2d' && (
            <div
              class="pointer-events-none absolute z-10 glass-plate-strong rounded px-3 py-2 text-[11px] font-mono-data shadow-lg"
              style={{
                left: `${Math.min(Math.max(12, hovered.sx + 14), maxTooltipLeft)}px`,
                top: `${Math.max(10, hovered.sy - 52)}px`,
              }}
            >
              {hovered.split === 'Test' ? (
                <>
                  <div class="text-[var(--ink-primary)] font-semibold">
                    Réel : {hovered.trueLabel} &rarr; Prédit : {hovered.predLabel}
                  </div>
                  <div class="text-[var(--ink-secondary)] tabular-nums">
                    {hovered.coords} | Confiance {((hovered.confidence || 0) * 100).toFixed(0)}% |{' '}
                    <span class={hovered.correct ? 'text-[var(--status-ok)]' : 'text-[var(--status-err)]'}>
                      {hovered.correct ? 'CORRECT' : 'ERREUR'}
                    </span>
                  </div>
                </>
              ) : (
                <>
                  <div class="text-[var(--ink-primary)] font-semibold">
                    Observation Train — Classe : {hovered.trueLabel}
                  </div>
                  <div class="text-[var(--ink-secondary)] tabular-nums">{hovered.coords}</div>
                </>
              )}
            </div>
          )}
        </div>
      )}

      {/* Legend */}
      {data && (
        <div class="flex flex-wrap items-center justify-between gap-3 text-xs font-mono-data">
          <div class="flex flex-wrap items-center gap-4">
            {data.classes.map((cls, idx) => (
              <span key={cls} class="inline-flex items-center gap-1.5 text-[var(--ink-primary)]">
                <span
                  class="inline-block w-3 h-3 rounded-xs"
                  style={{ backgroundColor: idx < 4 ? `var(--series-${idx + 1})` : legendPal[idx % legendPal.length] }}
                />
                {cls}
              </span>
            ))}
          </div>
          <span class="text-[11px] text-[var(--ink-muted)]">
            Points cerclés rouge = observations Test mal classées
          </span>
        </div>
      )}
    </div>
  );
}
