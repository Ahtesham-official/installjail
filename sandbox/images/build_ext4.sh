#!/usr/bin/env bash
# Build node-sandbox.ext4 rootfs image from the InstallJail sandbox Dockerfile.
# Run on an Azure Ubuntu Linux host with Docker and e2fsprogs installed.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SANDBOX_DIR="$(dirname "$SCRIPT_DIR")"
IMAGE_TAG="${IMAGE_TAG:-installjail-sandbox:latest}"
OUT_EXT4="${OUT_EXT4:-$SCRIPT_DIR/node-sandbox.ext4}"
SIZE_MB="${SIZE_MB:-512}"

TMP_ROOTFS="$(mktemp -d)"
CID=""
cleanup() {
    if [[ -n "$CID" ]]; then
        docker rm -f "$CID" >/dev/null 2>&1 || true
    fi
    rm -rf "$TMP_ROOTFS"
}
trap cleanup EXIT

echo "[1/4] Building Docker image $IMAGE_TAG..."
docker build -t "$IMAGE_TAG" -f "$SANDBOX_DIR/docker/Dockerfile" "$SANDBOX_DIR/docker"

echo "[2/4] Exporting container rootfs..."
CID="$(docker create "$IMAGE_TAG")"
docker export "$CID" | tar -x -C "$TMP_ROOTFS"

echo "[3/4] Creating ${SIZE_MB}MB ext4 image at $OUT_EXT4..."
truncate -s "${SIZE_MB}M" "$OUT_EXT4"
mkfs.ext4 -F -q -d "$TMP_ROOTFS" "$OUT_EXT4"

echo "[4/4] Done: $OUT_EXT4"
