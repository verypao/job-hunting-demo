import unittest
from pathlib import Path


FIXTURE = (Path(__file__).resolve().parent / "fixtures" / "synthetic_html" / "liepin.html").read_text("utf-8")


class LiepinScraperTests(unittest.TestCase):
    def test_parse_liepin_synthetic_html_sample_to_raw_job(self) -> None:
        from jobhunt.scrapers.liepin import parse_liepin_html

        jobs = parse_liepin_html(FIXTURE)

        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].source, "liepin")
        self.assertEqual(jobs[0].payload["company"], "猎聘机器人")
        self.assertEqual(jobs[0].payload["city"], "深圳")

    def test_fetch_uses_page_limit_and_random_delay(self) -> None:
        from jobhunt.scrapers.liepin import LiepinScraper

        pages_seen: list[int] = []
        sleeps: list[float] = []

        def fetch_page(keyword: str, city: str, page: int) -> str:
            pages_seen.append(page)
            return FIXTURE

        scraper = LiepinScraper(
            page_fetcher=fetch_page,
            max_pages=2,
            sleep_fn=sleeps.append,
            random_fn=lambda lower, upper: 5.0,
        )

        jobs = scraper.fetch("AI", "深圳", pages=7)

        self.assertEqual(pages_seen, [1, 2])
        self.assertEqual(len(jobs), 2)
        self.assertEqual(sleeps, [5.0])

    def test_fetch_failure_returns_collected_jobs_without_raising(self) -> None:
        from jobhunt.scrapers.liepin import LiepinScraper

        def fetch_page(keyword: str, city: str, page: int) -> str:
            if page == 1:
                return FIXTURE
            raise RuntimeError("blocked")

        scraper = LiepinScraper(page_fetcher=fetch_page, sleep_fn=lambda seconds: None)

        jobs = scraper.fetch("AI", "深圳", pages=2)

        self.assertEqual(len(jobs), 1)
        self.assertIn("blocked", scraper.last_error)


if __name__ == "__main__":
    unittest.main()
