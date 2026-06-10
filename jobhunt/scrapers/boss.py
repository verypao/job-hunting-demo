from __future__ import annotations

import os
import random
import time
from collections.abc import Callable, Sequence
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlencode, urljoin

import requests
from bs4 import BeautifulSoup

from jobhunt.scrapers.base import BaseScraper, RawJob


Channel = Callable[[str, str, int], str]
RandomFn = Callable[[float, float], float]
SleepFn = Callable[[float], None]


class BossScraper(BaseScraper):
    """Read-only Boss scraper with ordered fallback channels."""

    def __init__(
        self,
        channels: Sequence[tuple[str, Channel]] | None = None,
        max_pages: int = 3,
        delay_range: tuple[float, float] = (3.0, 8.0),
        render_wait_seconds: float = 5.0,
        random_fn: RandomFn = random.uniform,
        sleep_fn: SleepFn = time.sleep,
    ) -> None:
        self.max_pages = max(1, max_pages)
        self.delay_range = delay_range
        self.render_wait_seconds = render_wait_seconds
        self.random_fn = random_fn
        self.sleep_fn = sleep_fn
        self.last_errors: dict[str, str] = {}
        self.channels = list(channels) if channels is not None else [
            ("browser_attach", self._browser_attach),
            ("browser_incognito", self._browser_incognito),
            ("cookie_requests", self._cookie_requests),
            ("anonymous_requests", self._anonymous_requests),
        ]

    def fetch(self, keyword: str, city: str, pages: int) -> list[RawJob]:
        page_count = max(1, min(pages, self.max_pages))
        self.last_errors = {}

        for name, channel in self.channels:
            jobs: list[RawJob] = []
            try:
                for page in range(1, page_count + 1):
                    html = channel(keyword, city, page)
                    jobs.extend(parse_boss_html(html))
                    if page < page_count:
                        self.sleep_fn(self.random_fn(*self.delay_range))
            except Exception as exc:
                self.last_errors[name] = str(exc)
                continue

            if jobs:
                return jobs
            self.last_errors[name] = "no jobs parsed"

        return []

    def _browser_attach(self, keyword: str, city: str, page: int) -> str:
        try:
            from DrissionPage import ChromiumOptions, ChromiumPage
        except ImportError as exc:
            raise RuntimeError("DrissionPage is not installed") from exc

        browser_page = ChromiumPage(_chromium_options_from_env(ChromiumOptions))
        browser_page.get(_boss_search_url(keyword, city, page))
        self.sleep_fn(self.render_wait_seconds)
        return str(browser_page.html)

    def _browser_incognito(self, keyword: str, city: str, page: int) -> str:
        try:
            from DrissionPage import ChromiumOptions, ChromiumPage
        except ImportError as exc:
            raise RuntimeError("DrissionPage is not installed") from exc

        options = ChromiumOptions()
        if hasattr(options, "incognito"):
            options.incognito()
        browser_page = ChromiumPage(options)
        browser_page.get(_boss_search_url(keyword, city, page))
        return str(browser_page.html)

    def _cookie_requests(self, keyword: str, city: str, page: int) -> str:
        cookie = os.getenv("JOBHUNT_BOSS_COOKIE", "")
        if not cookie:
            raise RuntimeError("JOBHUNT_BOSS_COOKIE is not configured")
        return _request_boss(keyword, city, page, cookie=cookie)

    def _anonymous_requests(self, keyword: str, city: str, page: int) -> str:
        return _request_boss(keyword, city, page, cookie="")


def parse_boss_html(html: str) -> list[RawJob]:
    parser = _BossCardParser()
    parser.feed(html)
    jobs = [RawJob(source="boss", payload=payload) for payload in parser.cards]
    if jobs:
        return jobs
    return _parse_boss_search_cards(html)


def _request_boss(keyword: str, city: str, page: int, cookie: str) -> str:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36"
        ),
        "Referer": "https://www.zhipin.com/",
    }
    if cookie:
        headers["Cookie"] = cookie
    response = requests.get(_boss_search_url(keyword, city, page), headers=headers, timeout=20)
    response.raise_for_status()
    return response.text


def _boss_search_url(keyword: str, city: str, page: int) -> str:
    query = urlencode({"query": keyword, "city": _boss_city_code(city), "page": page})
    return f"https://www.zhipin.com/web/geek/job?{query}"


def _boss_city_code(city: str) -> str:
    city_text = city.strip()
    return {
        "北京": "101010100",
        "上海": "101020100",
        "广州": "101280100",
        "深圳": "101280600",
        "杭州": "101210100",
        "福州": "101230100",
        "厦门": "101230200",
    }.get(city_text, city_text)


def _parse_boss_search_cards(html: str) -> list[RawJob]:
    soup = BeautifulSoup(html, "html.parser")
    jobs: list[RawJob] = []
    for card in soup.select(".job-card-wrapper, .job-card-box, li[class*='job-card']"):
        payload = _boss_search_card_payload(card)
        if payload.get("job_name") or payload.get("brand_name"):
            jobs.append(RawJob(source="boss", payload=payload))
    return jobs


def _boss_search_card_payload(card: Any) -> dict[str, str]:
    link = card.select_one("a[href*='/job_detail/']")
    payload = {
        "job_name": _select_text(card, ".job-name, [class*='job-name'], [class*='job-title']"),
        "brand_name": _select_text(card, ".company-name, [class*='company-name'], .boss-name"),
        "city_name": _select_text(card, ".job-area, [class*='job-area'], .company-location"),
        "salary_desc": _select_text(card, ".job-salary, .salary, [class*='salary']"),
        "job_desc": _select_text(card, ".job-info, [class*='job-info'], .tag-list"),
        "detail_url": "",
    }
    if link is not None:
        payload["detail_url"] = urljoin("https://www.zhipin.com", link.get("href", ""))
    return payload


def _select_text(card: Any, selector: str) -> str:
    node = card.select_one(selector)
    return node.get_text(" ", strip=True) if node is not None else ""


def _chromium_options_from_env(options_factory: Callable[[], Any]) -> Any:
    options = options_factory()
    browser_address = os.getenv("JOBHUNT_BOSS_BROWSER_ADDRESS", "")
    user_data_path = os.getenv("JOBHUNT_BOSS_USER_DATA_PATH", "")

    port = _debug_port(browser_address)
    if port is not None and hasattr(options, "set_local_port"):
        options.set_local_port(port)
    if user_data_path and hasattr(options, "set_user_data_path"):
        options.set_user_data_path(user_data_path)
    return options


def _debug_port(browser_address: str) -> int | None:
    if not browser_address:
        return None
    port_text = browser_address.rsplit(":", 1)[-1]
    try:
        return int(port_text)
    except ValueError:
        return None


class _BossCardParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.cards: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "article":
            return
        attrs_dict = {name: value or "" for name, value in attrs}
        if "job-card" not in attrs_dict.get("class", ""):
            return
        self.cards.append(_data_attrs(attrs_dict))


def _data_attrs(attrs: dict[str, str]) -> dict[str, str]:
    return {
        key.removeprefix("data-").replace("-", "_"): value.strip()
        for key, value in attrs.items()
        if key.startswith("data-")
    }
