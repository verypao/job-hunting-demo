from __future__ import annotations

import random
import time
from collections.abc import Callable
from urllib.parse import urlencode

import requests
from bs4 import BeautifulSoup

from jobhunt.scrapers.base import BaseScraper, RawJob


PageFetcher = Callable[[str, str, int], str]
RandomFn = Callable[[float, float], float]
SleepFn = Callable[[float], None]


class NowcoderScraper(BaseScraper):
    def __init__(
        self,
        page_fetcher: PageFetcher | None = None,
        max_pages: int = 3,
        delay_range: tuple[float, float] = (3.0, 8.0),
        random_fn: RandomFn = random.uniform,
        sleep_fn: SleepFn = time.sleep,
    ) -> None:
        self.page_fetcher = page_fetcher or _request_nowcoder
        self.max_pages = max(1, max_pages)
        self.delay_range = delay_range
        self.random_fn = random_fn
        self.sleep_fn = sleep_fn
        self.last_error = ""

    def fetch(self, keyword: str, city: str, pages: int) -> list[RawJob]:
        page_count = max(1, min(pages, self.max_pages))
        jobs: list[RawJob] = []
        self.last_error = ""

        for page in range(1, page_count + 1):
            try:
                jobs.extend(parse_nowcoder_html(self.page_fetcher(keyword, city, page)))
            except Exception as exc:
                self.last_error = str(exc)
                break
            if page < page_count:
                self.sleep_fn(self.random_fn(*self.delay_range))

        return jobs


def parse_nowcoder_html(html: str) -> list[RawJob]:
    soup = BeautifulSoup(html, "html.parser")
    jobs: list[RawJob] = []
    for card in soup.select("article.job-card"):
        payload = {
            key.removeprefix("data-").replace("-", "_"): value.strip()
            for key, value in card.attrs.items()
            if key.startswith("data-") and isinstance(value, str)
        }
        if payload:
            jobs.append(RawJob(source="nowcoder", payload=payload))
    return jobs


def _request_nowcoder(keyword: str, city: str, page: int) -> str:
    query = urlencode({"query": keyword, "city": city, "page": page})
    url = f"https://www.nowcoder.com/jobs/recommend/campus?{query}"
    response = requests.get(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36"
            )
        },
        timeout=20,
    )
    response.raise_for_status()
    return response.text
