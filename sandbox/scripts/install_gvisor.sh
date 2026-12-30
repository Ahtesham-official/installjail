#!/usr/bin/env bash
set -euo pipefail

# Clean up any broken apt source from earlier attempts
sudo rm -f /etc/apt/sources.list.d/gvisor.list

ARCH="$(uname -m)"
URL="https://storage.googleapis.com/gvisor/releases/release/latest/${ARCH}"

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

cd "$TMP_DIR"
echo "Downloading gVisor (runsc) for ${ARCH}..."
wget -q --show-progress \
  "${URL}/runsc" \
  "${URL}/runsc.sha512" \
  "${URL}/containerd-shim-runsc-v1" \
  "${URL}/containerd-shim-runsc-v1.sha512"

sha512sum -c runsc.sha512 -c containerd-shim-runsc-v1.sha512
chmod a+rx runsc containerd-shim-runsc-v1
sudo mv runsc containerd-shim-runsc-v1 /usr/local/bin/

echo "Configuring Docker to use runsc..."
sudo runsc install
sudo systemctl restart docker

echo "Done! Verify with: sudo python3 -m sandbox.run_smoke_test --runtime runsc"
