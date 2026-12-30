"""Safe host-side npm tarball pre-fetcher (downloads without executing scripts)."""

from __future__ import annotations

import io
import json
import re
import tarfile
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

# Strict npm package name validation (scoped and unscoped)
_NPM_NAME_RE = re.compile(r"^(?:@[a-z0-9-~][a-z0-9-._~]*/)?[a-z0-9-~][a-z0-9-._~]*$")


def validate_package_name(name: str) -> str:
    """Validate an npm package name to prevent URL/path injection."""
    cleaned = name.strip()
    if not cleaned or len(cleaned) > 214 or not _NPM_NAME_RE.match(cleaned):
        raise ValueError(f"Invalid npm package name: {name!r}")
    return cleaned


def safe_extract_tarball(tar_bytes: bytes, dest_dir: Path) -> Path:
    """Extract an npm `.tgz` safely without path traversal, symlinks, or script execution."""
    dest_root = dest_dir.resolve()
    dest_root.mkdir(parents=True, exist_ok=True)

    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:gz") as tf:
        for member in tf.getmembers():
            if member.issym() or member.islnk():
                raise ValueError(f"Blocked symlink/hardlink in tarball: {member.name}")
            if not (member.isfile() or member.isdir()):
                continue

            # npm tarballs usually wrap files under a top-level `package/` directory
            rel = member.name
            if rel.startswith("package/"):
                rel = rel[len("package/") :]
            elif rel == "package":
                continue

            target = (dest_root / rel).resolve()
            if target != dest_root and dest_root not in target.parents:
                raise ValueError(f"Blocked path traversal in tarball: {member.name}")

            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                extracted = tf.extractfile(member)
                if extracted is not None:
                    target.write_bytes(extracted.read())

    return dest_root


class NpmFetcher:
    """Fetches npm package metadata and tarballs from the npm registry on the host."""

    def __init__(
        self,
        registry_url: str = "https://registry.npmjs.org",
        timeout_seconds: int = 15,
    ) -> None:
        self.registry_url = registry_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def fetch_metadata(self, package_name: str, version: str = "latest") -> dict[str, Any]:
        """Fetch package version metadata from registry.npmjs.org."""
        safe_name = validate_package_name(package_name)
        encoded_name = urllib.parse.quote(safe_name, safe="@/")
        encoded_ver = urllib.parse.quote(version.strip() or "latest", safe="")
        url = f"{self.registry_url}/{encoded_name}/{encoded_ver}"

        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def download_and_extract(
        self,
        package_name: str,
        dest_dir: Path,
        *,
        version: str = "latest",
    ) -> tuple[Path, dict[str, Any]]:
        """Download tarball for `package_name@version` and extract safely to `dest_dir`."""
        meta = self.fetch_metadata(package_name, version=version)
        tarball_url = meta.get("dist", {}).get("tarball")
        if not tarball_url or not str(tarball_url).startswith("https://"):
            raise ValueError(f"Missing or non-HTTPS tarball URL for {package_name}@{version}")

        req = urllib.request.Request(str(tarball_url))
        with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
            tar_bytes = resp.read()

        extracted_dir = safe_extract_tarball(tar_bytes, dest_dir)
        return extracted_dir, meta
