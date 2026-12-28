import gzip
import json
import stat
import tarfile
import tempfile
import zipfile
from pathlib import PureWindowsPath

from fastapi import HTTPException


def safe(name):
    parts = name.removesuffix("/").split("/")
    if (
        len(name) > 240
        or "\\" in name
        or any(
            p in ("", ".", "..")
            or p.endswith((" ", "."))
            or PureWindowsPath(p).is_reserved()
            or any(ord(c) < 32 or c in ':*?"<>|' for c in p)
            for p in parts
        )
    ):
        raise ValueError("Unsafe path")
    name.encode()
    return name


def kind(name, c):
    try:
        if "/" in safe(name):
            raise ValueError()
    except ValueError:
        raise HTTPException(400, "Invalid filename")
    for ext in ("package.json", ".tar.gz", ".tgz", ".whl", ".zip"):
        if ext in c.allowed_extensions and (
            name == ext if ext == "package.json" else name.lower().endswith(ext)
        ):
            return ext.lstrip(".")
    raise HTTPException(415, "Unsupported format")


def manifest(data):
    if len(data) > 1048576 or not isinstance(json.loads(data.decode()), dict):
        raise ValueError()
    return data.decode()


def inspect_package(path, fmt, c, dest=None):
    """Validate all entries. Only materialize regular files in a new private directory for Docker."""
    budget = c.max_expanded_mb * 1048576
    seen = set()
    has_files = False
    manifests = {}

    def entry(name, size, directory, source):
        nonlocal budget, has_files
        key = safe(name).rstrip("/").casefold()
        budget -= size
        if (
            key in seen
            or len(seen) >= c.max_entries
            or budget < 0
            or size < 0
            or (directory and size)
        ):
            raise ValueError()
        seen.add(key)
        if directory:
            return
        has_files = True
        data = source.read(size + 1)
        if len(data) != size:
            raise ValueError()
        if name.split("/")[-1] == "package.json" and name.count("/") <= 1:
            manifests[name] = manifest(data)
        if dest:
            target = dest / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as f:
                f.write(data)

    if fmt == "package.json":
        with path.open("rb") as f:
            entry(fmt, path.stat().st_size, False, f)
    elif fmt in ("zip", "whl"):
        with zipfile.ZipFile(path) as z:
            for member in z.infolist():
                if (
                    stat.S_IFMT(member.external_attr >> 16)
                    not in (0, stat.S_IFREG, stat.S_IFDIR)
                    or member.compress_type not in (0, 8)
                    or member.flag_bits & 1
                ):
                    raise ValueError()
                with z.open(member) as f:
                    entry(member.orig_filename, member.file_size, member.is_dir(), f)
            if fmt == "whl" and not any(n.endswith(".dist-info/wheel") for n in seen):
                raise ValueError()
    else:
        with gzip.open(path) as stream, tempfile.TemporaryFile() as tmp:
            while block := stream.read(65536):
                if tmp.tell() + len(block) > budget + c.max_entries * 1024 + 10240:
                    raise ValueError()
                tmp.write(block)
            tmp.seek(0)
            with tarfile.open(fileobj=tmp, mode="r:") as tar:
                for m in tar:
                    if (
                        m.type
                        not in (tarfile.REGTYPE, tarfile.AREGTYPE, tarfile.DIRTYPE)
                        or m.sparse is not None
                    ):
                        raise ValueError()
                    entry(
                        m.name,
                        m.size,
                        m.isdir(),
                        None if m.isdir() else tar.extractfile(m),
                    )
    if not seen or not has_files:
        raise ValueError()
    root = (
        "package.json"
        if "package.json" in manifests
        else next(iter(manifests), None)
        if len(manifests) == 1
        else None
    )
    return manifests.get(root), root
