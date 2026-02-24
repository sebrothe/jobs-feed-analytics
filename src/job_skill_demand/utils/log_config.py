import logging

from job_skill_demand.utils.paths import _find_project_root


def _configure_logging() -> None:
    log_path = str(_find_project_root() / "jobs.log")
    logging.basicConfig(
        filename=log_path,
        encoding="utf-8",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
