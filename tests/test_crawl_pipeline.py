import tempfile
import unittest
from pathlib import Path

from click.testing import CliRunner

from jobhunt.scrapers.base import RawJob


class _FakeScraper:
    def __init__(self, jobs: list[RawJob] | None = None, error: Exception | None = None) -> None:
        self.jobs = jobs or []
        self.error = error
        self.calls: list[tuple[str, str, int]] = []

    def fetch(self, keyword: str, city: str, pages: int) -> list[RawJob]:
        self.calls.append((keyword, city, pages))
        if self.error:
            raise self.error
        return self.jobs


class _FakeConsole:
    def __init__(self) -> None:
        self.messages: list[str] = []

    def log(self, message: str) -> None:
        self.messages.append(message)


class CrawlPipelineTests(unittest.TestCase):
    def test_deduplicate_jobs_keeps_first_job_by_storage_fingerprint(self) -> None:
        from jobhunt.pipeline.dedup import deduplicate_jobs
        from jobhunt.storage.db import Job

        first = Job(source="boss", company="A", title="T", city="上海", salary="20k")
        duplicate = Job(source="boss", company="A", title="T", city="上海", salary="99k")

        self.assertEqual(deduplicate_jobs([first, duplicate]), [first])

    def test_crawl_jobs_normalizes_dedups_writes_sqlite_and_isolates_site_failures(self) -> None:
        from jobhunt.pipeline.crawl import crawl_jobs
        from jobhunt.storage.db import JobStore

        tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(tempdir.cleanup)
        store = JobStore(Path(tempdir.name) / "jobs.sqlite")
        self.addCleanup(store.close)
        console = _FakeConsole()

        boss_job = RawJob(
            source="boss",
            payload={
                "job_name": "CV Engineer",
                "brand_name": "Vision Co",
                "city_name": "上海",
                "salary_desc": "20k-30k",
            },
        )
        nowcoder_job = RawJob(
            source="nowcoder",
            payload={
                "name": "ML Engineer",
                "company_name": "AI Co",
                "work_city": "北京",
                "salary": "18k-25k",
            },
        )
        scrapers = {
            "boss": _FakeScraper([boss_job, boss_job]),
            "nowcoder": _FakeScraper([nowcoder_job]),
            "liepin": _FakeScraper(error=RuntimeError("site blocked")),
        }

        result = crawl_jobs(
            scrapers=scrapers,
            store=store,
            keywords=["AI"],
            cities=["上海"],
            pages=2,
            seen_at="2026-06-09T12:00:00+00:00",
            console=console,
        )

        self.assertEqual(result.fetched, 3)
        self.assertEqual(result.stored, 2)
        self.assertEqual(result.errors, {"liepin": "site blocked"})
        self.assertEqual(len(store.list_all()), 2)
        self.assertEqual(scrapers["boss"].calls, [("AI", "上海", 2)])
        self.assertTrue(any("crawl.site.error site=liepin" in message for message in console.messages))

    def test_crawl_cli_help_exposes_site_pages_keyword_city_and_database_options(self) -> None:
        from jobhunt.cli import main

        result = CliRunner().invoke(main, ["crawl", "--help"])

        self.assertEqual(result.exit_code, 0, result.output)
        for option in ("--site", "--pages", "--keyword", "--city", "--database-path"):
            self.assertIn(option, result.output)

    def test_crawl_cli_runs_pipeline_with_configured_site_factory(self) -> None:
        import jobhunt.cli as cli
        from jobhunt.storage.db import JobStore

        tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(tempdir.cleanup)
        db_path = Path(tempdir.name) / "jobs.sqlite"
        original_factories = cli.SITE_FACTORIES
        raw_job = RawJob(
            source="boss",
            payload={
                "job_name": "CV Engineer",
                "brand_name": "Vision Co",
                "city_name": "上海",
            },
        )
        cli.SITE_FACTORIES = {"boss": lambda: _FakeScraper([raw_job, raw_job])}
        try:
            result = CliRunner().invoke(
                cli.main,
                [
                    "crawl",
                    "--site",
                    "boss",
                    "--keyword",
                    "AI",
                    "--city",
                    "上海",
                    "--pages",
                    "1",
                    "--database-path",
                    str(db_path),
                ],
            )
        finally:
            cli.SITE_FACTORIES = original_factories

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("stored=1", result.output)
        self.assertEqual(len(JobStore(db_path).list_all()), 1)

    def test_search_cli_prints_crawled_job_details(self) -> None:
        import jobhunt.cli as cli

        tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(tempdir.cleanup)
        db_path = Path(tempdir.name) / "jobs.sqlite"
        original_factories = cli.SITE_FACTORIES
        raw_job = RawJob(
            source="boss",
            payload={
                "job_name": "推理加速部署工程师",
                "brand_name": "加速科技",
                "city_name": "深圳",
                "salary_desc": "30k-50k",
                "detail_url": "https://www.zhipin.com/job_detail/demo.html",
            },
        )
        cli.SITE_FACTORIES = {"boss": lambda: _FakeScraper([raw_job])}
        try:
            result = CliRunner().invoke(
                cli.main,
                [
                    "search",
                    "--site",
                    "boss",
                    "--keyword",
                    "推理加速",
                    "--city",
                    "深圳",
                    "--pages",
                    "1",
                    "--database-path",
                    str(db_path),
                ],
            )
        finally:
            cli.SITE_FACTORIES = original_factories

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("推理加速部署工程师", result.output)
        self.assertIn("加速科技", result.output)
        self.assertIn("深圳", result.output)
        self.assertIn("30k-50k", result.output)
        self.assertIn("https://www.zhipin.com/job_detail/demo.html", result.output)

    def test_search_cli_matches_space_separated_keyword_terms(self) -> None:
        import jobhunt.cli as cli

        tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(tempdir.cleanup)
        db_path = Path(tempdir.name) / "jobs.sqlite"
        original_factories = cli.SITE_FACTORIES
        raw_job = RawJob(
            source="boss",
            payload={
                "job_name": "模型部署工程师",
                "brand_name": "加速科技",
                "city_name": "上海",
                "salary_desc": "30k-50k",
            },
        )
        cli.SITE_FACTORIES = {"boss": lambda: _FakeScraper([raw_job])}
        try:
            result = CliRunner().invoke(
                cli.main,
                [
                    "search",
                    "--site",
                    "boss",
                    "--keyword",
                    "推理加速 部署工程师",
                    "--city",
                    "上海",
                    "--pages",
                    "1",
                    "--database-path",
                    str(db_path),
                ],
            )
        finally:
            cli.SITE_FACTORIES = original_factories

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("模型部署工程师", result.output)


if __name__ == "__main__":
    unittest.main()
