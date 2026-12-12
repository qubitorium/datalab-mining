import { useState } from 'preact/hooks';
import type { TreeNode } from '../studio/types';

interface LayoutNode {
  node: TreeNode;
  x: number;
  y: number;
  parentX?: number;
  parentY?: number;
  edgeLabel?: string;
}

interface Props {
  tree: TreeNode;
  title: string;
}

export function DecisionTreeSvg({ tree, title }: Props) {
  const [zoom, setZoom] = useState(1);

  // Reingold-Tilford style simple tidy layout using leaf index ordering
  const nodes: LayoutNode[] = [];
  const nodeW = 166;
  const nodeH = 74;
  const hGap = 24;
  const vGap = 116;

  let leafCounter = 0;

  function countLeaves(n: TreeNode): number {
    if (n.is_leaf || (!n.left && !n.right)) return 1;
    return (n.left ? countLeaves(n.left) : 0) + (n.right ? countLeaves(n.right) : 0);
  }

  function layout(n: TreeNode, depth: number): { x: number; y: number } {
    const y = 36 + depth * vGap;
    if (n.is_leaf || (!n.left && !n.right)) {
      const x = 36 + leafCounter * (nodeW + hGap) + nodeW / 2;
      leafCounter += 1;
      nodes.push({ node: n, x, y });
      return { x, y };
    }
    const leftPos = n.left ? layout(n.left, depth + 1) : null;
    const rightPos = n.right ? layout(n.right, depth + 1) : null;
    const x = leftPos && rightPos ? (leftPos.x + rightPos.x) / 2 : (leftPos || rightPos)!.x;
    nodes.push({ node: n, x, y });
    return { x, y };
  }

  layout(tree, 0);

  // Compute edges cleanly by matching child ids
  const posById = new Map<number, { x: number; y: number }>();
  nodes.forEach((ln) => posById.set(ln.node.id, { x: ln.x, y: ln.y }));

  const edges: { x1: number; y1: number; x2: number; y2: number; label: string }[] = [];
  function collectEdges(n: TreeNode) {
    const p = posById.get(n.id);
    if (!p || n.is_leaf) return;
    if (n.left) {
      const c = posById.get(n.left.id)!;
      edges.push({ x1: p.x, y1: p.y + nodeH, x2: c.x, y2: c.y, label: 'Oui (<=)' });
      collectEdges(n.left);
    }
    if (n.right) {
      const c = posById.get(n.right.id)!;
      edges.push({ x1: p.x, y1: p.y + nodeH, x2: c.x, y2: c.y, label: 'Non (>)' });
      collectEdges(n.right);
    }
  }
  collectEdges(tree);

  const totalLeaves = Math.max(1, countLeaves(tree));
  const maxDepth = Math.max(...nodes.map((n) => Math.round((n.y - 36) / vGap)));
  const svgW = Math.max(640, totalLeaves * (nodeW + hGap) + 72);
  const svgH = Math.max(260, (maxDepth + 1) * vGap + 40);

  return (
    <div class="glass-plate rounded-lg p-4 flex flex-col gap-3">
      <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] pb-2.5">
        <div>
          <h4 class="font-display text-sm font-bold text-[var(--ink-primary)]">{title}</h4>
          <p class="text-xs text-[var(--ink-secondary)]">
            Noeuds internes : règle de coupure & impureté | Feuilles encadrées : classe prédite majoritaire.
          </p>
        </div>
        <div class="inline-flex items-center gap-1.5 font-mono-data text-xs">
          <button type="button" onClick={() => setZoom((z) => Math.max(0.45, +(z - 0.15).toFixed(2)))} class="dl-btn-ghost !py-1 !px-2.5">
            -
          </button>
          <span class="px-2 text-[var(--ink-secondary)] tabular-nums">{Math.round(zoom * 100)}%</span>
          <button type="button" onClick={() => setZoom((z) => Math.min(1.6, +(z + 0.15).toFixed(2)))} class="dl-btn-ghost !py-1 !px-2.5">
            +
          </button>
          <button type="button" onClick={() => setZoom(1)} class="dl-btn-ghost !py-1 !px-2.5">
            1:1
          </button>
        </div>
      </div>

      <div class="recessed-plate rounded-md overflow-auto max-h-[520px] p-2">
        <svg
          width={svgW * zoom}
          height={svgH * zoom}
          viewBox={`0 0 ${svgW} ${svgH}`}
          class="block mx-auto"
          role="img"
          aria-label={title}
        >
          {edges.map((e, idx) => {
            const midY = (e.y1 + e.y2) / 2;
            const pathD = `M ${e.x1} ${e.y1} C ${e.x1} ${midY}, ${e.x2} ${midY}, ${e.x2} ${e.y2}`;
            return (
              <g key={idx}>
                <path d={pathD} fill="none" stroke="var(--border-strong)" stroke-width="1.5" />
                <text
                  x={(e.x1 + e.x2) / 2}
                  y={midY - 3}
                  text-anchor="middle"
                  class="font-mono-data"
                  fill="var(--ink-muted)"
                  font-size="9"
                >
                  {e.label}
                </text>
              </g>
            );
          })}

          {nodes.map(({ node, x, y }) => {
            const rx = x - nodeW / 2;
            const isLeaf = node.is_leaf;
            return (
              <g key={node.id}>
                <rect
                  x={rx}
                  y={y}
                  width={nodeW}
                  height={nodeH}
                  rx="6"
                  fill={isLeaf ? 'var(--accent-soft)' : 'var(--bg-elevated)'}
                  stroke={isLeaf ? 'var(--accent)' : 'var(--border-strong)'}
                  stroke-width={isLeaf ? '1.5' : '1'}
                />
                {!isLeaf ? (
                  <>
                    <text x={x} y={y + 19} text-anchor="middle" class="font-mono-data" fill="var(--ink-primary)" font-size="10.5" font-weight="600">
                      {`${(node.feature || '').slice(0, 14)} <= ${node.threshold}`}
                    </text>
                    <text x={x} y={y + 36} text-anchor="middle" class="font-mono-data" fill="var(--ink-secondary)" font-size="9.5">
                      {`${node.criterion} = ${node.impurity} | n = ${node.samples}`}
                    </text>
                    <text x={x} y={y + 53} text-anchor="middle" class="font-mono-data" fill="var(--ink-muted)" font-size="9">
                      {`[${node.counts.join(', ')}]`}
                    </text>
                    <text x={x} y={y + 66} text-anchor="middle" class="font-mono-data" fill="var(--series-2)" font-size="9">
                      {`maj: ${node.predicted_class}`}
                    </text>
                  </>
                ) : (
                  <>
                    <text x={x} y={y + 20} text-anchor="middle" class="font-mono-data" fill="var(--accent)" font-size="9" font-weight="600">
                      FEUILLE
                    </text>
                    <text x={x} y={y + 38} text-anchor="middle" class="font-display" fill="var(--ink-primary)" font-size="12" font-weight="700">
                      {node.predicted_class}
                    </text>
                    <text x={x} y={y + 55} text-anchor="middle" class="font-mono-data" fill="var(--ink-secondary)" font-size="9.5">
                      {`n = ${node.samples} | [${node.counts.join(', ')}]`}
                    </text>
                  </>
                )}
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
}
