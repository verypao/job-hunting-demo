from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Protocol

from jobhunt.pipeline.dedup import deduplicate_jobs
from jobhunt.pipeline.normalize import normalize
from jobhunt.scrapers.base import RawJob
from jobhunt.storage.db import JobStore


class Scraper(Protocol):
    def fetch(self, keyword: str, city: str, pages: int) -> list[RawJob]:
        ...


class Logger(Protocol):
    def log(self, message: str) -> None:
        ...


@dataclass(slots=True)
class CrawlResult:
    fetched: int = 0
    stored: int = 0
    errors: dict[str, str] | None = None

    def __post_init__(self) -> None:
        if self.errors is None:
            self.errors = {}


def crawl_jobs(
    scrapers: Mapping[str, Scraper],
    store: JobStore,
    keywords: Iterable[str],
    cities: Iterable[str],
    pages: int,
    seen_at: str | None = None,
    console: Logger | None = None,
) -> CrawlResult:
    result = CrawlResult()
    for site, scraper in scrapers.items():
        for keyword in keywords:
            for city in cities:
                _log(console, f"crawl.site.start site={site} keyword={keyword} city={city} pages={pages}")
                try:
                    raw_jobs = scraper.fetch(keyword, city, pages)
                except Exception as exc:
                    result.errors[site] = str(exc)
                    _log(console, f"crawl.site.error site={site} error={exc}")
                    continue

                result.fetched += len(raw_jobs)
                jobs = deduplicate_jobs(normalize(raw_job) for raw_job in raw_jobs)
                for job in jobs:
                    store.upsert(job, seen_at=seen_at)
                result.stored += len(jobs)
                _log(console, f"crawl.site.done site={site} fetched={len(raw_jobs)} stored={len(jobs)}")
    return result


def _log(console: Logger | None, message: str) -> None:
    if console is not None:
        console.log(message)
