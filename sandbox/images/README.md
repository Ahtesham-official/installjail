# Sandbox Images (`node-sandbox.ext4`)

This directory holds the root filesystem image specification for InstallJail's cloud sandbox on Azure Ubuntu VMs.

- `build_ext4.sh` builds `installjail-sandbox:latest` from `sandbox/docker/Dockerfile`, exports its root filesystem, and formats a bounded `node-sandbox.ext4` image (`512 MB` default) using `mkfs.ext4 -d`.
- In container mode on Azure VMs, `sandbox/executor/launch.py` runs `installjail-sandbox:latest` directly with `--read-only`, `--network none`, `--cap-drop=ALL`, `--user 10001:10001`, and Azure resource limits.
- In microVM / loop-mounted VM mode on Azure Linux hosts, `node-sandbox.ext4` serves as the disposable rootfs image.
