"""Static analysis of npm manifests and lockfiles.

This module never executes package scripts or installs anything. It only reads
JSON files and builds an in-memory dependency graph.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

DEPENDENCY_SECTIONS = (
    "dependencies",
    "devDependencies",
    "optionalDependencies",
    "peerDependencies",
)

CORE_LIFECYCLE_SCRIPTS = ("preinstall", "install", "postinstall", "prepare")

EXACT_VERSION_RE = re.compile(
    r"^[v=\s]*\d+(?:\.\d+){0,2}(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$"
)
GIT_URL_RE = re.compile(
    r"^(?:git(?:\+ssh|\+https|\+git)?://|git@|ssh://|https?://.*\.git(?:/|$))",
    re.IGNORECASE,
)
FILE_SPEC_RE = re.compile(
    r"^(?:file|link|port|workspace)\s*:", re.IGNORECASE
)
ALIAS_RE = re.compile(r"^npm:(?P<target>[^@]+)@(?P<version>.+)$", re.DOTALL)
REGISTRY_URL_RE = re.compile(r"^https?://", re.IGNORECASE)


class PackageManifestError(Exception):
    """Raised when a package manifest cannot be interpreted."""


@dataclass(frozen=True)
class NormalizedSpec:
    name: str
    spec: str
    alias: str | None = None


@dataclass(frozen=True)
class LockfileEntry:
    name: str
    version: str | None
    path: str
    dev: bool = False
    optional: bool = False
    peer: bool = False
    linked: bool = False
    resolved: str | None = None
    has_install_script: bool | None = None


@dataclass(frozen=True)
class Dependency:
    name: str
    spec: str
    resolved_version: str | None
    dev: bool = False
    optional: bool = False
    peer: bool = False
    source: str = "package.json"
    dependency_kind: str = "direct"
    lockfile_path: str | None = None
    registry: bool = True
    alias: str | None = None
    version_status: str = "unresolved"
    notes: tuple[str, ...] = field(default_factory=tuple)

    @property
    def is_pinned(self) -> bool:
        return self.version_status in {"locked", "exact"}

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "alias": self.alias,
            "spec": self.spec,
            "version": self.resolved_version,
            "resolved_version": self.resolved_version,
            "version_status": self.version_status,
            "dev": self.dev,
            "optional": self.optional,
            "peer": self.peer,
            "source": self.source,
            "dependency_kind": self.dependency_kind,
            "lockfile_path": self.lockfile_path,
            "registry": self.registry,
            "is_pinned": self.is_pinned,
            "notes": list(self.notes),
        }


@dataclass
class PackageAnalysis:
    manifest_path: Path | None
    package_root: Path | None
    status: str = "failed"
    present: bool = False
    valid_json: bool = False
    parse_error: str | None = None
    name: str = "unknown"
    version: str = "unknown"
    description: str | None = None
    license: str | None = None
    package_type: str | None = None
    engines: dict[str, str] = field(default_factory=dict)
    package_manager: str | None = None
    scripts: dict[str, str] = field(default_factory=dict)
    dependencies: tuple[Dependency, ...] = ()
    direct_dependencies: tuple[Dependency, ...] = ()
    transitive_dependencies: tuple[Dependency, ...] = ()
    lockfile_present: bool = False
    lockfile_path: Path | None = None
    lockfile_version: int | None = None
    lockfile_valid: bool = False
    lockfile_error: str | None = None
    warnings: tuple[str, ...] = ()
    errors: tuple[str, ...] = ()
    anomalies: tuple[dict[str, Any], ...] = ()
    raw_manifest: dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def dependency_count(self) -> int:
        return len(self.dependencies)

    @property
    def direct_dependency_count(self) -> int:
        return len(self.direct_dependencies)

    @property
    def transitive_dependency_count(self) -> int:
        return len(self.transitive_dependencies)

    def to_dict(self) -> dict[str, Any]:
        return {
            "present": self.present,
            "valid_json": self.valid_json,
            "status": self.status,
            "manifest_path": _display_path(self.manifest_path),
            "package_root": _display_path(self.package_root),
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "license": self.license,
            "package_type": self.package_type,
            "engines": dict(self.engines),
            "package_manager": self.package_manager,
            "script_names": sorted(self.scripts),
            "dependencies": [dep.to_dict() for dep in self.dependencies],
            "direct_dependencies": [dep.to_dict() for dep in self.direct_dependencies],
            "transitive_dependencies": [dep.to_dict() for dep in self.transitive_dependencies],
            "counts": {
                "total": self.dependency_count,
                "direct": self.direct_dependency_count,
                "transitive": self.transitive_dependency_count,
                "dev": sum(1 for dep in self.dependencies if dep.dev),
                "optional": sum(1 for dep in self.dependencies if dep.optional),
                "peer": sum(1 for dep in self.dependencies if dep.peer),
                "non_registry": sum(1 for dep in self.dependencies if not dep.registry),
            },
            "lockfile": {
                "present": self.lockfile_present,
                "path": _display_path(self.lockfile_path),
                "version": self.lockfile_version,
                "valid": self.lockfile_valid,
                "error": self.lockfile_error,
            },
            "warnings": list(self.warnings),
            "errors": list(self.errors),
            "anomalies": list(self.anomalies),
        }


def _display_path(path: Path | None) -> str | None:
    return None if path is None else str(path)


def _as_mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _load_json(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"Unable to read {path.name}: {exc.strerror or exc}"
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return None, f"Invalid JSON in {path.name}: {exc}"
    if not isinstance(data, dict):
        return None, f"Invalid {path.name}: top-level value must be a JSON object"
    return data, None


def _normalize_spec(raw_name: str, spec: Any) -> NormalizedSpec | None:
    if not isinstance(spec, str) or not spec.strip():
        return None
    value = spec.strip()
    match = ALIAS_RE.match(value)
    if match:
        target = match.group("target").strip()
        version = match.group("version").strip()
        if target and version:
            alias = raw_name if target != raw_name else None
            return NormalizedSpec(name=target, spec=version, alias=alias)
    if value.startswith("npm:"):
        return None
    return NormalizedSpec(name=raw_name, spec=value, alias=None)


def _classify_spec(spec: str) -> tuple[bool, str]:
    value = spec.strip()
    if GIT_URL_RE.match(value) or value.startswith("git+"):
        return False, "non_registry"
    if FILE_SPEC_RE.match(value):
        return False, "non_registry"
    if REGISTRY_URL_RE.match(value) or value.lower().endswith((".tgz", ".tar.gz")):
        return False, "non_registry"
    if EXACT_VERSION_RE.match(value):
        return True, "exact"
    if value.startswith(("^", "~", ">=", "<=", ">", "<", "=")) or " " in value or "||" in value:
        return True, "range"
    if value.lower() in {"latest", "next", "beta", "canary", "*"}:
        return True, "range"
    return True, "range"


def _failed_result(message: str, manifest_path: Path | None, package_root: Path | None) -> PackageAnalysis:
    return PackageAnalysis(
        manifest_path=manifest_path,
        package_root=package_root,
        status="failed",
        present=manifest_path is not None and manifest_path.exists(),
        valid_json=False,
        parse_error=message,
        errors=(message,),
    )


def analyze_package_path(package_path: str | Path) -> PackageAnalysis:
    """Analyze a package directory or a package.json file.

    Missing, unreadable, or malformed manifests produce a populated failed or
    partial result instead of an exception.
    """

    path = Path(package_path).expanduser()
    if path.exists() and path.is_file():
        if path.name != "package.json":
            return _failed_result(
                f"Expected a package directory or package.json, got {path.name}",
                path,
                path.parent,
            )
        manifest_path = path
        package_root = path.parent
    elif path.exists() and path.is_dir():
        manifest_path = path / "package.json"
        package_root = path
    else:
        return _failed_result(f"Package path does not exist: {path}", path, None)

    if not manifest_path.exists():
        return _failed_result(f"Missing package.json in {package_root}", manifest_path, package_root)

    manifest, error = _load_json(manifest_path)
    if manifest is None:
        result = _failed_result(error or "Invalid package.json", manifest_path, package_root)
        result.present = True
        return result

    return _build_analysis(manifest, manifest_path, package_root)


def analyze_package_json(
    package_json_text: str,
    *,
    package_root: str | Path | None = None,
) -> PackageAnalysis:
    """Analyze package.json content directly, optionally with a lockfile nearby."""

    if not isinstance(package_json_text, str):
        raise TypeError("package_json_text must be a string")
    try:
        manifest = json.loads(package_json_text)
    except json.JSONDecodeError as exc:
        root = Path(package_root).expanduser() if package_root is not None else None
        manifest_path = root / "package.json" if root is not None else None
        result = _failed_result(f"Invalid JSON in package.json: {exc}", manifest_path, root)
        if root is not None:
            result.present = True
        return result
    if not isinstance(manifest, dict):
        return _failed_result(
            "Invalid package.json: top-level value must be a JSON object",
            None,
            Path(package_root).expanduser() if package_root is not None else None,
        )

    root = Path(package_root).expanduser() if package_root is not None else None
    manifest_path = root / "package.json" if root is not None else None
    return _build_analysis(manifest, manifest_path, root)


def _build_analysis(
    manifest: Mapping[str, Any],
    manifest_path: Path | None,
    package_root: Path | None,
) -> PackageAnalysis:
    warnings: list[str] = []
    errors: list[str] = []
    anomalies: list[dict[str, Any]] = []

    name = manifest.get("name")
    version = manifest.get("version")
    if not isinstance(name, str) or not name.strip():
        name = package_root.name if package_root is not None and package_root.name else "unknown"
        warnings.append("package.json has no valid name; using the directory name")
        anomalies.append(
            {
                "code": "MISSING_NAME",
                "severity": "LOW",
                "message": "package.json does not define a valid name.",
                "points_hint": 3,
            }
        )
    if not isinstance(version, str) or not version.strip():
        version = "unknown"
        warnings.append("package.json has no valid version; exact vulnerability matching is limited")
        anomalies.append(
            {
                "code": "MISSING_VERSION",
                "severity": "LOW",
                "message": "package.json does not define a valid version.",
                "points_hint": 3,
            }
        )

    scripts_raw = manifest.get("scripts", {})
    scripts: dict[str, str] = {}
    if not isinstance(scripts_raw, dict):
        errors.append("The 'scripts' field is not an object; script analysis was skipped.")
        anomalies.append(
            {
                "code": "INVALID_SCRIPTS_FIELD",
                "severity": "MEDIUM",
                "message": "The 'scripts' field is not a JSON object.",
                "points_hint": 8,
            }
        )
    else:
        for script_name, script_body in scripts_raw.items():
            if isinstance(script_body, str):
                scripts[str(script_name)] = script_body
            else:
                warnings.append(f"Script '{script_name}' is not a string and was skipped.")
                anomalies.append(
                    {
                        "code": "NON_STRING_SCRIPT",
                        "severity": "LOW",
                        "message": f"Script '{script_name}' is not a string.",
                        "points_hint": 1,
                    }
                )

    direct: list[Dependency] = []
    seen_direct: set[tuple[str, str]] = set()
    for section in DEPENDENCY_SECTIONS:
        section_value = manifest.get(section, {})
        if not isinstance(section_value, dict):
            warnings.append(f"'{section}' is not an object and was skipped.")
            continue
        is_peer = section == "peerDependencies"
        for raw_name, raw_spec in section_value.items():
            normalized = _normalize_spec(str(raw_name), raw_spec)
            if normalized is None:
                warnings.append(
                    f"Dependency '{raw_name}' has an invalid version specification and was skipped."
                )
                anomalies.append(
                    {
                        "code": "INVALID_DEPENDENCY_SPEC",
                        "severity": "MEDIUM",
                        "message": f"Dependency '{raw_name}' has an empty or invalid version specification.",
                        "points_hint": 5,
                    }
                )
                continue
            registry, version_status = _classify_spec(normalized.spec)
            dependency = Dependency(
                name=normalized.name,
                spec=normalized.spec,
                resolved_version=None,
                dev=section == "devDependencies",
                optional=section == "optionalDependencies",
                peer=is_peer,
                source=section,
                dependency_kind="direct",
                registry=registry,
                alias=normalized.alias,
                version_status=version_status,
            )
            marker = (normalized.name, normalized.spec)
            if marker not in seen_direct:
                seen_direct.add(marker)
                direct.append(dependency)

    lockfile_path = package_root / "package-lock.json" if package_root is not None else None
    lockfile_present = bool(lockfile_path is not None and lockfile_path.exists())
    lockfile_version: int | None = None
    lockfile_valid = False
    lockfile_error: str | None = None
    lock_entries: list[LockfileEntry] = []

    if lockfile_path is not None:
        if lockfile_present:
            lockfile, lock_error = _load_json(lockfile_path)
            if lockfile is None:
                lockfile_error = lock_error or "Unable to read package-lock.json"
                warnings.append(lockfile_error)
                anomalies.append(
                    {
                        "code": "MALFORMED_LOCKFILE",
                        "severity": "LOW",
                        "message": "package-lock.json could not be parsed; transitive dependencies are incomplete.",
                        "points_hint": 4,
                    }
                )
            else:
                lockfile_version = _lockfile_version(lockfile)
                try:
                    lock_entries = _extract_lockfile_entries(lockfile, lockfile_version)
                    lockfile_valid = True
                except Exception as exc:
                    lockfile_error = f"Unable to interpret package-lock.json: {exc}"
                    warnings.append(lockfile_error)
                    anomalies.append(
                        {
                            "code": "MALFORMED_LOCKFILE",
                            "severity": "LOW",
                            "message": "package-lock.json could not be interpreted; transitive dependencies are incomplete.",
                            "points_hint": 4,
                        }
                    )
        else:
            if direct and any(dep.registry for dep in direct):
                warnings.append(
                    "No package-lock.json found; transitive dependencies and exact versions are limited."
                )
                anomalies.append(
                    {
                        "code": "MISSING_LOCKFILE",
                        "severity": "LOW",
                        "message": "No package-lock.json was found; dependency resolution is incomplete.",
                        "points_hint": 4,
                    }
                )
            elif direct:
                warnings.append("No package-lock.json found; all direct dependencies are non-registry sources.")
            else:
                pass

    entries_by_name: dict[str, list[LockfileEntry]] = {}
    for entry in lock_entries:
        entries_by_name.setdefault(entry.name, []).append(entry)

    resolved_direct: list[Dependency] = []
    direct_keys: set[tuple[str, str]] = set()
    for dependency in direct:
        candidates = [
            entry
            for entry in entries_by_name.get(dependency.name, [])
            if entry.version and not entry.linked
        ]
        preferred = None
        for entry in candidates:
            if not entry.dev and not entry.optional:
                preferred = entry
                break
        if preferred is None and candidates:
            preferred = candidates[0]
        if preferred is not None:
            resolved_direct.append(
                Dependency(
                    name=dependency.name,
                    spec=dependency.spec,
                    resolved_version=preferred.version,
                    dev=dependency.dev,
                    optional=dependency.optional,
                    peer=dependency.peer,
                    source=f"{dependency.source}+package-lock.json",
                    dependency_kind="direct",
                    lockfile_path=preferred.path,
                    registry=dependency.registry,
                    alias=dependency.alias,
                    version_status="locked",
                    notes=dependency.notes,
                )
            )
            direct_keys.add((dependency.name, preferred.version))
        else:
            notes = list(dependency.notes)
            if dependency.registry and dependency.version_status == "range":
                notes.append(
                    "No locked version found; the declared range could not be resolved without a registry lookup."
                )
            resolved_direct.append(dependency)
            if dependency.registry and dependency.version_status != "non_registry":
                anomalies.append(
                    {
                        "code": "UNRESOLVED_DEPENDENCY",
                        "severity": "MEDIUM",
                        "message": f"Dependency '{dependency.name}' has no locked version.",
                        "points_hint": 6,
                    }
                )

    transitive: list[Dependency] = []
    for entry in lock_entries:
        if entry.linked:
            continue
        if not entry.version:
            continue
        if (entry.name, entry.version) in direct_keys:
            continue
        registry = not _is_non_registry_resolved(entry.resolved)
        transitive.append(
            Dependency(
                name=entry.name,
                spec=entry.version,
                resolved_version=entry.version,
                dev=entry.dev,
                optional=entry.optional,
                peer=entry.peer,
                source="package-lock.json",
                dependency_kind="transitive",
                lockfile_path=entry.path,
                registry=registry,
                version_status="locked" if registry else "non_registry",
            )
        )

    all_dependencies = tuple(
        sorted(
            tuple(resolved_direct + transitive),
            key=lambda item: (item.name.lower(), item.resolved_version or "", item.dev),
        )
    )

    if not lockfile_present and direct and any(dep.registry for dep in direct):
        status = "partial"
    elif lockfile_present and not lockfile_valid and direct:
        status = "partial"
    elif any(anomaly["code"] in {"MISSING_NAME", "MISSING_VERSION"} for anomaly in anomalies):
        status = "partial"
    else:
        status = "success"

    if not lock_entries and direct and lockfile_valid:
        warnings.append("The lockfile contains no resolvable package entries.")

    return PackageAnalysis(
        manifest_path=manifest_path,
        package_root=package_root,
        status=status,
        present=True,
        valid_json=True,
        name=name,
        version=version,
        description=manifest.get("description") if isinstance(manifest.get("description"), str) else None,
        license=manifest.get("license") if isinstance(manifest.get("license"), str) else None,
        package_type=manifest.get("type") if isinstance(manifest.get("type"), str) else None,
        engines={
            str(key): str(value)
            for key, value in _as_mapping(manifest.get("engines")).items()
        },
        package_manager=manifest.get("packageManager")
        if isinstance(manifest.get("packageManager"), str)
        else None,
        scripts=scripts,
        dependencies=all_dependencies,
        direct_dependencies=tuple(resolved_direct),
        transitive_dependencies=tuple(transitive),
        lockfile_present=lockfile_present,
        lockfile_path=lockfile_path,
        lockfile_version=lockfile_version,
        lockfile_valid=lockfile_valid,
        lockfile_error=lockfile_error,
        warnings=tuple(warnings),
        errors=tuple(errors),
        anomalies=tuple(anomalies),
    )


def _is_non_registry_resolved(resolved: str | None) -> bool:
    if not resolved:
        return False
    lowered = resolved.lower()
    return lowered.startswith(("git+", "git://", "ssh://", "file:", "link:"))


def _lockfile_version(lockfile: Mapping[str, Any]) -> int | None:
    value = lockfile.get("lockfileVersion")
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


def _extract_lockfile_entries(
    lockfile: Mapping[str, Any],
    version: int | None,
) -> list[LockfileEntry]:
    if version == 1:
        return _extract_v1_entries(lockfile.get("dependencies"))
    packages = lockfile.get("packages")
    if isinstance(packages, dict):
        return _extract_v23_packages(packages)
    legacy = lockfile.get("dependencies")
    if isinstance(legacy, dict):
        return _extract_v1_entries(legacy)
    return []


def _extract_v1_entries(dependencies: Any, prefix: str = "") -> list[LockfileEntry]:
    if not isinstance(dependencies, dict):
        return []
    entries: list[LockfileEntry] = []
    for name, entry in dependencies.items():
        if not isinstance(entry, dict):
            continue
        path = f"{prefix}node_modules/{name}" if not prefix else f"{prefix}/{name}"
        entry_version = entry.get("version") if isinstance(entry.get("version"), str) else None
        resolved = entry.get("resolved") if isinstance(entry.get("resolved"), str) else None
        entries.append(
            LockfileEntry(
                name=name,
                version=entry_version,
                path=path,
                dev=bool(entry.get("dev", False)),
                optional=bool(entry.get("optional", False)),
                peer=bool(entry.get("peer", False)),
                linked=False,
                resolved=resolved,
            )
        )
        nested = entry.get("dependencies")
        if isinstance(nested, dict):
            entries.extend(_extract_v1_entries(nested, path))
    return entries


def _extract_v23_packages(packages: Mapping[str, Any]) -> list[LockfileEntry]:
    entries: list[LockfileEntry] = []
    for path, entry in packages.items():
        if not isinstance(entry, dict):
            continue
        if path == "":
            continue
        if entry.get("link"):
            entries.append(
                LockfileEntry(
                    name=entry.get("name") if isinstance(entry.get("name"), str) else _name_from_path(path),
                    version=None,
                    path=path,
                    linked=True,
                    resolved=entry.get("resolved") if isinstance(entry.get("resolved"), str) else None,
                )
            )
            continue
        entry_version = entry.get("version") if isinstance(entry.get("version"), str) else None
        entries.append(
            LockfileEntry(
                name=entry.get("name") if isinstance(entry.get("name"), str) else _name_from_path(path),
                version=entry_version,
                path=path,
                dev=bool(entry.get("dev", False)),
                optional=bool(entry.get("optional", False)),
                peer=bool(entry.get("peer", False)),
                linked=False,
                resolved=entry.get("resolved") if isinstance(entry.get("resolved"), str) else None,
                has_install_script=bool(entry["hasInstallScript"])
                if isinstance(entry.get("hasInstallScript"), bool)
                else None,
            )
        )
    return entries


def _name_from_path(path: str) -> str:
    marker = "node_modules/"
    if marker in path:
        return path.rsplit(marker, 1)[-1]
    return path


def dependencies_from_manifest(manifest: Mapping[str, Any]) -> dict[str, str]:
    """Return a flattened name -> version-spec map for lightweight callers."""

    result: dict[str, str] = {}
    for section in DEPENDENCY_SECTIONS:
        section_value = _as_mapping(manifest.get(section))
        for raw_name, raw_spec in section_value.items():
            normalized = _normalize_spec(str(raw_name), raw_spec)
            if normalized is not None:
                result[normalized.name] = normalized.spec
    return result


def iter_dependency_specs(
    manifest: Mapping[str, Any],
) -> Iterable[tuple[str, str, bool]]:
    for section in DEPENDENCY_SECTIONS:
        for raw_name, raw_spec in _as_mapping(manifest.get(section)).items():
            normalized = _normalize_spec(str(raw_name), raw_spec)
            if normalized is not None:
                yield normalized.name, normalized.spec, section == "devDependencies"