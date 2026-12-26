# InstallJail Sandbox Container
# Ubuntu-based isolated execution environment for untrusted npm packages.
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive \
    NODE_ENV=production \
    NPM_CONFIG_UPDATE_NOTIFIER=false \
    NPM_CONFIG_FUND=false \
    NPM_CONFIG_AUDIT=false

# Install Node.js, npm, and strace for syscall-level process/file/network monitoring.
# Clean apt caches to keep the image minimal.
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    nodejs \
    npm \
    strace \
    && rm -rf /var/lib/apt/lists/*

# Create an unprivileged non-root user and group (UID/GID 10001).
RUN groupadd --gid 10001 sandbox \
    && useradd --uid 10001 --gid 10001 --create-home --home-dir /home/sandbox --shell /bin/bash sandbox

# Create isolated working and telemetry directories owned by the non-root user.
RUN mkdir -p /sandbox/work /sandbox/telemetry /home/sandbox/.npm \
    && chown -R sandbox:sandbox /sandbox /home/sandbox

WORKDIR /sandbox/work

# Drop privileges permanently for container execution.
USER sandbox:sandbox

# Default idle command; execution_manager invokes package commands explicitly.
CMD ["sleep", "infinity"]
