import unittest
from pathlib import Path


FIXTURE = (Path(__file__).resolve().parent / "fixtures" / "synthetic_html" / "nowcoder.html").read_text("utf-8")


class NowcoderScraperTests(unittest.TestCase):
    def test_parse_nowcoder_synthetic_html_sample_to_raw_job(self) -> None:
        from jobhunt.scrapers.nowcoder import parse_nowcoder_html

        jobs = parse_nowcoder_html(FIXTURE)

        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].source, "nowcoder")
        self.assertEqual(jobs[0].payload["company_name"], "牛客科技")
        self.assertEqual(jobs[0].payload["work_city"], "北京")

    def test_fetch_uses_page_limit_and_random_delay(self) -> None:
        from jobhunt.scrapers.nowcoder import NowcoderScraper

        pages_seen: list[int] = []
        sleeps: list[float] = []

        def fetch_page(keyword: str, city: str, page: int) -> str:
            pages_seen.append(page)
            return FIXTURE

        scraper = NowcoderScraper(
            page_fetcher=fetch_page,
            max_pages=2,
            sleep_fn=sleeps.append,
            random_fn=lambda lower, upper: 6.0,
        )

        jobs = scraper.fetch("AI", "北京", pages=9)

        self.assertEqual(pages_seen, [1, 2])
        self.assertEqual(len(jobs), 2)
        self.assertEqual(sleeps, [6.0])

    def test_fetch_failure_returns_collected_jobs_without_raising(self) -> None:
        from jobhunt.scrapers.nowcoder import NowcoderScraper

        def fetch_page(keyword: str, city: str, page: int) -> str:
            if page == 1:
                return FIXTURE
            raise RuntimeError("blocked")

        scraper = NowcoderScraper(page_fetcher=fetch_page, sleep_fn=lambda seconds: None)

        jobs = scraper.fetch("AI", "北京", pages=2)

        self.assertEqual(len(jobs), 1)
        self.assertIn("blocked", scraper.last_error)


if __name__ == "__main__":
    unittest.main()
