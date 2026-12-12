#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "[DataLab] Vérification du build frontend..."
if [ ! -f "$ROOT_DIR/frontend/dist/index.html" ]; then
  echo "[DataLab] Construction de l'interface Astro..."
  (cd "$ROOT_DIR/frontend" && npm run build)
fi

echo "[DataLab] Démarrage du serveur Flask unifié sur http://127.0.0.1:5000"
cd "$ROOT_DIR/backend"
exec uv run python app.py
