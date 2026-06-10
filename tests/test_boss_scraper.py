import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch


FIXTURE = (Path(__file__).resolve().parent / "fixtures" / "synthetic_html" / "boss.html").read_text("utf-8")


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

    def test_parse_boss_synthetic_html_sample_to_raw_job(self) -> None:
        from jobhunt.scrapers.boss import parse_boss_html

        jobs = parse_boss_html(FIXTURE)

        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].source, "boss")
        self.assertEqual(jobs[0].payload["brand_name"], "Example AI")
        self.assertEqual(jobs[0].payload["city_name"], "上海")

    def test_boss_search_url_uses_city_code_for_known_main_site_cities(self) -> None:
        from jobhunt.scrapers.boss import _boss_search_url

        url = _boss_search_url("部署工程师", "深圳", 1)

        self.assertIn("query=%E9%83%A8%E7%BD%B2%E5%B7%A5%E7%A8%8B%E5%B8%88", url)
        self.assertIn("city=101280600", url)
        self.assertNotIn("city=%E6%B7%B1%E5%9C%B3", url)

    def test_parse_boss_real_search_card_markup_to_raw_job(self) -> None:
        from jobhunt.scrapers.boss import parse_boss_html

        html = """
        <ul class="job-list-box">
          <li class="job-card-box">
            <a class="job-card-left" href="/job_detail/abc.html">
              <span class="job-name">大模型推理部署工程师</span>
            </a>
            <span class="job-salary">30-60K</span>
            <span class="boss-name">腾讯</span>
            <span class="company-location"> 上海·浦东新区 </span>
            <div class="job-info">CUDA TensorRT vLLM</div>
          </li>
        </ul>
        """

        jobs = parse_boss_html(html)

        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].payload["job_name"], "大模型推理部署工程师")
        self.assertEqual(jobs[0].payload["brand_name"], "腾讯")
        self.assertEqual(jobs[0].payload["city_name"], "上海·浦东新区")
        self.assertEqual(jobs[0].payload["salary_desc"], "30-60K")
        self.assertEqual(jobs[0].payload["detail_url"], "https://www.zhipin.com/job_detail/abc.html")

    def test_all_failed_channels_return_empty_list_without_raising(self) -> None:
        from jobhunt.scrapers.boss import BossScraper

        scraper = BossScraper(
            channels=[("browser_attach", lambda keyword, city, page: (_ for _ in ()).throw(RuntimeError("blocked")))],
            sleep_fn=lambda seconds: None,
        )

        self.assertEqual(scraper.fetch("AI", "上海", pages=1), [])

    def test_browser_attach_uses_configured_debug_port_and_profile_path(self) -> None:
        from jobhunt.scrapers.boss import BossScraper

        class FakeChromiumOptions:
            def __init__(self) -> None:
                self.local_port: int | None = None
                self.user_data_path: str | None = None

            def set_local_port(self, port: int) -> None:
                self.local_port = port

            def set_user_data_path(self, path: str) -> None:
                self.user_data_path = path

        class FakeChromiumPage:
            created_options: list[FakeChromiumOptions | None] = []

            def __init__(self, options: FakeChromiumOptions | None = None) -> None:
                self.created_options.append(options)
                self.html = FIXTURE

            def get(self, url: str) -> None:
                self.url = url

        fake_module = types.SimpleNamespace(ChromiumOptions=FakeChromiumOptions, ChromiumPage=FakeChromiumPage)

        sleeps: list[float] = []

        with patch.dict(sys.modules, {"DrissionPage": fake_module}):
            with patch.dict(
                "os.environ",
                {
                    "JOBHUNT_BOSS_BROWSER_ADDRESS": "127.0.0.1:9222",
                    "JOBHUNT_BOSS_USER_DATA_PATH": "/tmp/boss-profile",
                },
            ):
                html = BossScraper(channels=[], sleep_fn=sleeps.append)._browser_attach("AI", "上海", 1)

        options = FakeChromiumPage.created_options[0]
        self.assertEqual(html, FIXTURE)
        self.assertIsNotNone(options)
        self.assertEqual(options.local_port, 9222)
        self.assertEqual(options.user_data_path, "/tmp/boss-profile")
        self.assertEqual(sleeps, [5.0])


if __name__ == "__main__":
    unittest.main()
