import logging
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

from ..database.database import now
from ..database.repository import get, recover, transition
from ..models.analysis import Job
from ..schemas.common import Behavior, Risk
from . import report_service
from . import risk_engine_service as risk
from . import sandbox_service as sandbox

logger = logging.getLogger(__name__)


def invoke(fn, schema, mode, path, fmt, c):
    start = time.monotonic()
    try:
        result = schema.model_validate(fn(path, fmt, c), strict=True)
        if result.integration_mode != mode:
            raise ValueError()
        if mode == "real":
            if result.status == "success" and (
                (schema is Risk and result.risk_score is None)
                or (schema is Behavior and not result.sandbox_job_id)
            ):
                raise ValueError()
            result.duration = time.monotonic() - start
        result.model_dump_json()
        return result
    except Exception:
        logger.exception("%s integration failed", schema.__name__)
        return schema(
            status="failed",
            integration_mode=mode,
            warnings=[schema.__name__ + " analysis failed"],
        )


class Workers:
    def __init__(self, c, db):
        self.c, self.db = c, db
        self.modes = {"risk_engine": risk.mode(c), "sandbox": sandbox.mode(c)}
        with db.begin() as s:
            recover(s)
        self.jobs = ThreadPoolExecutor(c.max_concurrent_jobs)
        self.parts = ThreadPoolExecutor(2 * c.max_concurrent_jobs)
        logger.info("integrations %s", self.modes)

    def close(self):
        self.jobs.shutdown(cancel_futures=True)
        self.parts.shutdown(cancel_futures=True)
        with self.db.begin() as s:
            recover(s)

    def run(self, key):
        futures = {}
        try:
            with self.db.begin() as db:
                if not transition(
                    db,
                    key,
                    ["QUEUED"],
                    direct_only=True,
                    status="RUNNING",
                    progress=10,
                    started_at=now(),
                ):
                    return
                job = get(db, Job, key)
                pkg = job.package
            logger.info("running %s", key)
            start = time.monotonic()
            results = {}
            for name, fn, schema in (
                ("risk_engine", risk.analyze, Risk),
                ("sandbox", sandbox.analyze, Behavior),
            ):
                mode = self.modes[name]
                if mode == "unavailable":
                    results[name] = schema(
                        status="unavailable",
                        integration_mode=mode,
                        warnings=[name + " unavailable"],
                    )
                else:
                    future = self.parts.submit(
                        invoke,
                        fn,
                        schema,
                        mode,
                        self.c.upload_dir / pkg.storage,
                        pkg.package_type,
                        self.c,
                    )
                    futures[future] = (name, schema, mode)
            while futures:
                left = self.c.analysis_timeout_seconds - (time.monotonic() - start)
                if left <= 0:
                    for name, schema, mode in futures.values():
                        results[name] = schema(
                            status="timeout",
                            integration_mode=mode,
                            warnings=[name + " timeout"],
                            duration=self.c.analysis_timeout_seconds,
                        )
                    break
                done, _ = wait(
                    futures, timeout=min(left, 0.2), return_when=FIRST_COMPLETED
                )
                for f in done:
                    results[futures.pop(f)[0]] = f.result()
                with self.db.begin() as db:
                    if get(db, Job, key).status != "RUNNING":
                        return
                    if done:
                        transition(
                            db, key, ["RUNNING"], progress=10 + 40 * len(results)
                        )
            report = report_service.build(
                job,
                results["risk_engine"],
                results["sandbox"],
                time.monotonic() - start,
            )
            report_service.publish(self.db, self.c.report_dir, report)
            logger.info("analysis %s %s", key, report.analysis_status)
        except Exception:
            logger.exception("worker failed %s", key)
            with self.db.begin() as db:
                transition(
                    db,
                    key,
                    ["QUEUED", "RUNNING"],
                    direct_only=True,
                    status="FAILED",
                    error="Worker failure",
                    completed_at=now(),
                )
        finally:
            for f in futures:
                f.cancel()
