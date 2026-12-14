"""Scheduled jobs: daily data and forecast refresh, then the anomaly scan.

``python -m worker.main`` starts the scheduler; ``--once refresh`` or
``--once scan`` runs one job and exits.
"""

import argparse
import logging
from collections.abc import Callable

from apscheduler.schedulers.blocking import BlockingScheduler
from sqlalchemy import Connection, create_engine

from api.settings import get_settings
from worker import jobs

log = logging.getLogger("citypulse.worker")

JOBS: dict[str, Callable[[Connection], int]] = {"refresh": jobs.refresh, "scan": jobs.scan}


def run(name: str) -> None:
    """One job in its own transaction; a failure is logged and the scheduler
    tries again the next day."""
    engine = create_engine(get_settings().database_url)
    try:
        with engine.begin() as connection:
            JOBS[name](connection)
    except Exception:
        log.exception("%s failed", name)
    finally:
        engine.dispose()


def build_scheduler() -> BlockingScheduler:
    scheduler = BlockingScheduler(timezone="Europe/Istanbul")
    # CAMS publishes the previous day's analysis overnight.
    scheduler.add_job(run, "cron", args=["refresh"], hour=6, minute=30, id="refresh")
    scheduler.add_job(run, "cron", args=["scan"], hour=7, minute=0, id="scan")
    return scheduler


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", choices=sorted(JOBS), help="run one job now and exit")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    if args.once:
        run(args.once)
        return
    log.info("worker started")
    build_scheduler().start()


if __name__ == "__main__":
    main()
