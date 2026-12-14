"""Scheduled jobs: daily data refresh, forecast refresh and anomaly scan.

Only a heartbeat is registered for now; the real jobs are added once the
pipeline and the models exist.
"""

import logging

from apscheduler.schedulers.blocking import BlockingScheduler

log = logging.getLogger("citypulse.worker")


def heartbeat() -> None:
    log.info("worker alive")


def build_scheduler() -> BlockingScheduler:
    scheduler = BlockingScheduler(timezone="Europe/Istanbul")
    scheduler.add_job(heartbeat, "interval", minutes=10, id="heartbeat")
    return scheduler


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    heartbeat()
    build_scheduler().start()


if __name__ == "__main__":
    main()
