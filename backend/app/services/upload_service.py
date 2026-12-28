import gzip
import hashlib
import logging
import struct
import tarfile
import zipfile
import zlib

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..core.security import inspect_package, kind
from ..database.database import uid
from ..database.repository import add
from ..models.package import Package

logger = logging.getLogger(__name__)


def upload(file, c, db):
    fmt = kind(file.filename or "", c)
    key = uid()
    path = c.upload_dir / key
    digest = hashlib.sha256()
    size = 0
    keep = False
    created = False
    try:
        with path.open("xb") as out:
            created = True
            while chunk := file.file.read(65536):
                size += len(chunk)
                if size > c.max_upload_size_mb * 1048576:
                    raise HTTPException(413, "Upload too large")
                digest.update(chunk)
                out.write(chunk)
        try:
            inspect_package(path, fmt, c)
        except (
            ValueError,
            RuntimeError,
            EOFError,
            OverflowError,
            zipfile.BadZipFile,
            gzip.BadGzipFile,
            tarfile.TarError,
            zlib.error,
            struct.error,
            NotImplementedError,
        ):
            raise HTTPException(400, "Invalid or unsafe package") from None
        with db() as session:
            try:
                item = add(
                    session,
                    Package(
                        package_id=key,
                        storage=key,
                        original_filename=file.filename,
                        file_size=size,
                        sha256=digest.hexdigest(),
                        package_type=fmt,
                    ),
                )
                session.commit()
                keep = True
                logger.info("uploaded %s", key)
                return item, False
            except IntegrityError:
                session.rollback()
                existing = session.scalar(
                    select(Package).where(Package.sha256 == digest.hexdigest())
                )
                if not existing:
                    raise
                return existing, True
    finally:
        if created and not keep:
            path.unlink(missing_ok=True)
