import tempfile
import unittest
from pathlib import Path

from click.testing import CliRunner

from jobhunt.config import Settings
from jobhunt.storage.db import Job, JobStore


class _FakeBitableClient:
    def __init__(self, existing_ids: set[str] | None = None, stars: dict[str, bool] | None = None) -> None:
        self.existing_ids = existing_ids or set()
        self.stars = stars or {}
        self.created: list[Job] = []

    def exists(self, job_id: str) -> bool:
        return job_id in self.existing_ids

    def create(self, job: Job) -> None:
        self.created.append(job)
        self.existing_ids.add(job.id)

    def iter_stars(self) -> dict[str, bool]:
        return self.stars


class _ExplodingClient:
    def exists(self, job_id: str) -> bool:
        raise AssertionError("client should not be called without credentials")


class FeishuSyncTests(unittest.TestCase):
    def _store(self) -> JobStore:
        tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(tempdir.cleanup)
        return JobStore(Path(tempdir.name) / "jobs.sqlite")

    def _settings(self) -> Settings:
        return Settings(
            feishu_app_id="app-id",
            feishu_app_secret="secret",
            feishu_app_token="token",
            feishu_table_id="table",
        )

    def test_push_skips_existing_records_and_does_not_push_uncommented_jobs(self) -> None:
        from jobhunt.sync.feishu import FeishuSync

        store = self._store()
        existing = Job(source="boss", company="A", title="T", city="上海", ai_comment="亮点:a;风险:b")
        new = Job(source="nowcoder", company="B", title="T", city="北京", ai_comment="亮点:c;风险:d")
        uncommented = Job(source="liepin", company="C", title="T", city="深圳")
        for job in (existing, new, uncommented):
            store.upsert(job, seen_at="2026-06-09T12:00:00+00:00")
        client = _FakeBitableClient(existing_ids={existing.id})

        result = FeishuSync(settings=self._settings(), client=client).push(store)

        self.assertFalse(result.skipped)
        self.assertEqual(result.pushed, 1)
        self.assertEqual(result.unchanged, 1)
        self.assertEqual([job.id for job in client.created], [new.id])

    def test_pull_writes_back_starred_state(self) -> None:
        from jobhunt.sync.feishu import FeishuSync

        store = self._store()
        job = Job(source="boss", company="A", title="T", city="上海", ai_comment="亮点:a;风险:b")
        store.upsert(job, seen_at="2026-06-09T12:00:00+00:00")

        result = FeishuSync(settings=self._settings(), client=_FakeBitableClient(stars={job.id: True})).pull(store)

        self.assertEqual(result.pulled, 1)
        self.assertTrue(store.get(job.id).starred)

    def test_missing_credentials_skip_without_calling_client(self) -> None:
        from jobhunt.sync.feishu import FeishuSync

        result = FeishuSync(settings=Settings(), client=_ExplodingClient()).push(self._store())

        self.assertTrue(result.skipped)
        self.assertEqual(result.pushed, 0)

    def test_export_starred_writes_followup_list(self) -> None:
        from jobhunt.sync.feishu import export_starred

        tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(tempdir.cleanup)
        store = JobStore(Path(tempdir.name) / "jobs.sqlite")
        job = Job(source="boss", company="A", title="T", city="上海", ai_comment="亮点:a;风险:b", starred=True)
        store.upsert(job, seen_at="2026-06-09T12:00:00+00:00")
        output = Path(tempdir.name) / "starred.md"

        export_starred(store, output)

        content = output.read_text("utf-8")
        self.assertIn("T", content)
        self.assertIn("A", content)

    def test_sync_cli_help_and_export_starred_help(self) -> None:
        from jobhunt.cli import main

        sync_help = CliRunner().invoke(main, ["sync", "--help"])
        export_help = CliRunner().invoke(main, ["export-starred", "--help"])

        self.assertEqual(sync_help.exit_code, 0, sync_help.output)
        self.assertIn("push", sync_help.output)
        self.assertIn("pull", sync_help.output)
        self.assertIn("--database-path", sync_help.output)
        self.assertEqual(export_help.exit_code, 0, export_help.output)
        self.assertIn("--output", export_help.output)


if __name__ == "__main__":
    unittest.main()
