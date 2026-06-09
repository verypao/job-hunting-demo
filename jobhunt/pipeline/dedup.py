from __future__ import annotations

from collections.abc import Iterable

from jobhunt.storage.db import Job


def deduplicate_jobs(jobs: Iterable[Job]) -> list[Job]:
    seen: set[str] = set()
    unique_jobs: list[Job] = []
    for job in jobs:
        if job.id in seen:
            continue
        seen.add(job.id)
        unique_jobs.append(job)
    return unique_jobs
