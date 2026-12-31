#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SERVICE_SRC="${REPO_DIR}/sandbox/systemd/installjail-worker.service"
ENV_EXAMPLE="${REPO_DIR}/sandbox/systemd/worker.env.example"

sudo mkdir -p /etc/installjail
if [ ! -f /etc/installjail/worker.env ]; then
  sudo cp "${ENV_EXAMPLE}" /etc/installjail/worker.env
  sudo chmod 600 /etc/installjail/worker.env
  echo "Created /etc/installjail/worker.env (edit it to set INSTALLJAIL_BACKEND_URL and INSTALLJAIL_API_KEY)."
fi

sudo cp "${SERVICE_SRC}" /etc/systemd/system/installjail-worker.service
sudo sed -i "s|WorkingDirectory=.*|WorkingDirectory=${REPO_DIR}|" /etc/systemd/system/installjail-worker.service

sudo systemctl daemon-reload
sudo systemctl enable --now installjail-worker

echo "installjail-worker service installed and started."
echo "Check status: sudo systemctl status installjail-worker"
echo "View logs:    sudo journalctl -u installjail-worker -f"
