import unittest
from pathlib import Path


FIXTURE = (Path(__file__).resolve().parent / "fixtures" / "html" / "boss.html").read_text("utf-8")


class BossScraperTests(unittest.TestCase):
    def test_fallback_chain_tries_channels_in_priority_order_until_data(self) -> None:
        from jobhunt.scrapers.boss import BossScraper

        calls: list[tuple[str, int]] = []

        def fail(name: str):
            def channel(keyword: str, city: str, page: int) -> str:
                calls.append((name, page))
                raise RuntimeError(f"{name} unavailable")

            return channel

        def success(keyword: str, city: str, page: int) -> str:
            calls.append(("cookie", page))
            return FIXTURE

        scraper = BossScraper(
            channels=[
                ("browser_attach", fail("browser_attach")),
                ("browser_incognito", fail("browser_incognito")),
                ("cookie_requests", success),
                ("anonymous_requests", fail("anonymous_requests")),
            ],
            sleep_fn=lambda seconds: None,
        )

        jobs = scraper.fetch("AI", "上海", pages=2)

        self.assertEqual([name for name, _ in calls], ["browser_attach", "browser_incognito", "cookie", "cookie"])
        self.assertEqual(len(jobs), 2)
        self.assertEqual(jobs[0].source, "boss")
        self.assertEqual(jobs[0].payload["job_name"], "Computer Vision Engineer")

    def test_fetch_respects_page_limit_and_random_delay_between_pages(self) -> None:
        from jobhunt.scrapers.boss import BossScraper

        pages_seen: list[int] = []
        sleeps: list[float] = []

        def success(keyword: str, city: str, page: int) -> str:
            pages_seen.append(page)
            return FIXTURE

        scraper = BossScraper(
            channels=[("cookie_requests", success)],
            max_pages=3,
            sleep_fn=sleeps.append,
            random_fn=lambda lower, upper: 4.5,
        )

        jobs = scraper.fetch("AI", "上海", pages=99)

        self.assertEqual(pages_seen, [1, 2, 3])
        self.assertEqual(len(jobs), 3)
        self.assertEqual(sleeps, [4.5, 4.5])

    def test_parse_boss_html_sample_to_raw_job(self) -> None:
        from jobhunt.scrapers.boss import parse_boss_html

        jobs = parse_boss_html(FIXTURE)

        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].source, "boss")
        self.assertEqual(jobs[0].payload["brand_name"], "Example AI")
        self.assertEqual(jobs[0].payload["city_name"], "上海")

    def test_all_failed_channels_return_empty_list_without_raising(self) -> None:
        from jobhunt.scrapers.boss import BossScraper

        scraper = BossScraper(
            channels=[("browser_attach", lambda keyword, city, page: (_ for _ in ()).throw(RuntimeError("blocked")))],
            sleep_fn=lambda seconds: None,
        )

        self.assertEqual(scraper.fetch("AI", "上海", pages=1), [])


if __name__ == "__main__":
    unittest.main()
