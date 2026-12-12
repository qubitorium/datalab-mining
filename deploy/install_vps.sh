#!/usr/bin/env bash
set -euo pipefail

STAGE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="/opt/datalab"
CADDYFILE="/etc/caddy/Caddyfile"

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Run with sudo: sudo bash $0" >&2
  exit 1
fi

echo "==> 1. Installing backend code to ${APP_DIR}/backend"
mkdir -p "${APP_DIR}/backend"
rsync -a --delete \
  --exclude '.venv' \
  --exclude '__pycache__' \
  --exclude '.pytest_cache' \
  --exclude 'tests' \
  "${STAGE_DIR}/backend/" "${APP_DIR}/backend/"
chown -R deploy:deploy "${APP_DIR}"

echo "==> 2. Creating/updating Python venv (no pip cache to save disk)"
if [[ ! -d "${APP_DIR}/.venv" ]]; then
  sudo -u deploy python3 -m venv "${APP_DIR}/.venv"
fi
sudo -u deploy "${APP_DIR}/.venv/bin/pip" install --no-cache-dir --upgrade pip
sudo -u deploy "${APP_DIR}/.venv/bin/pip" install --no-cache-dir -r "${STAGE_DIR}/requirements.txt"

echo "==> 3. Installing and starting datalab.service"
install -m 0644 "${STAGE_DIR}/datalab.service" /etc/systemd/system/datalab.service
systemctl daemon-reload
systemctl enable datalab.service
systemctl restart datalab.service

echo "==> 4. Waiting for Flask health check on 127.0.0.1:8100"
for i in $(seq 1 20); do
  if curl -fsS http://127.0.0.1:8100/api/health >/dev/null 2>&1; then
    echo "    Health OK: $(curl -fsS http://127.0.0.1:8100/api/health)"
    break
  fi
  sleep 0.5
done
curl -fsS http://127.0.0.1:8100/api/health >/dev/null

echo "==> 5. Updating Caddyfile for api-datalab.orqenium.com (idempotent)"
if grep -q "api-datalab.orqenium.com" "${CADDYFILE}"; then
  echo "    api-datalab.orqenium.com already present in ${CADDYFILE}, skipping append."
else
  cp "${CADDYFILE}" "${CADDYFILE}.bak.datalab"
  cat "${STAGE_DIR}/caddy-datalab.conf" >> "${CADDYFILE}"
  if ! caddy validate --config "${CADDYFILE}" --adapter caddyfile; then
    echo "    Caddyfile validation failed! Restoring backup." >&2
    mv "${CADDYFILE}.bak.datalab" "${CADDYFILE}"
    exit 1
  fi
  rm -f "${CADDYFILE}.bak.datalab"
fi
systemctl reload caddy

echo "==> 6. Done! Service status & memory:"
systemctl --no-pager -l status datalab.service | head -n 15
