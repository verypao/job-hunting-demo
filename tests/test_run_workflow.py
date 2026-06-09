import tempfile
import unittest
from pathlib import Path

from click.testing import CliRunner

from jobhunt.scrapers.base import RawJob
from jobhunt.storage.db import JobStore


class _FakeScraper:
    def fetch(self, keyword: str, city: str, pages: int) -> list[RawJob]:
        return [
            RawJob(
                source="boss",
                payload={
                    "job_name": "CV Engineer",
                    "brand_name": "Vision Co",
                    "city_name": city,
                },
            )
        ]


class _FakeConsole:
    def __init__(self) -> None:
        self.messages: list[str] = []

    def log(self, message: str) -> None:
        self.messages.append(message)


class RunWorkflowTests(unittest.TestCase):
    def test_run_steps_continue_after_failure(self) -> None:
        from jobhunt.pipeline.run import run_steps

        calls: list[str] = []

        def ok_step() -> str:
            calls.append("crawl")
            return "stored=1"

        def bad_step() -> str:
            calls.append("enrich")
            raise RuntimeError("llm down")

        def final_step() -> str:
            calls.append("sync")
            return "skipped"

        result = run_steps([("crawl", ok_step), ("enrich", bad_step), ("sync", final_step)], console=_FakeConsole())

        self.assertEqual(calls, ["crawl", "enrich", "sync"])
        self.assertEqual([step.name for step in result], ["crawl", "enrich", "sync"])
        self.assertFalse(result[1].ok)
        self.assertIn("llm down", result[1].message)

    def test_run_cli_help_exposes_workflow_options(self) -> None:
        from jobhunt.cli import main

        result = CliRunner().invoke(main, ["run", "--help"])

        self.assertEqual(result.exit_code, 0, result.output)
        for option in ("--site", "--keyword", "--city", "--pages", "--database-path", "--skip-sync"):
            self.assertIn(option, result.output)

    def test_run_cli_crawls_then_skips_missing_enrich_and_sync_without_failing(self) -> None:
        import jobhunt.cli as cli

        tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(tempdir.cleanup)
        db_path = Path(tempdir.name) / "jobs.sqlite"
        original_factories = cli.SITE_FACTORIES
        cli.SITE_FACTORIES = {"boss": _FakeScraper}
        try:
            result = CliRunner().invoke(
                cli.main,
                [
                    "run",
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
        self.assertIn("run completed", result.output)
        self.assertIn("enrich skipped", result.output)
        self.assertIn("sync push skipped", result.output)
        self.assertEqual(len(JobStore(db_path).list_all()), 1)

    def test_cron_documentation_contains_staggered_run_examples(self) -> None:
        content = Path("docs/运行说明.md").read_text("utf-8")

        self.assertIn("jobhunt run", content)
        self.assertIn("cron", content.lower())
        self.assertIn("9", content)
        self.assertIn("18", content)


if __name__ == "__main__":
    unittest.main()
