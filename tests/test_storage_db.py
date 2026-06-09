import tempfile
import unittest
from pathlib import Path


class StorageDbTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tempdir.name) / "jobs.sqlite"

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def test_upsert_uses_fingerprint_and_duplicate_only_updates_last_seen(self) -> None:
        from jobhunt.storage.db import Job, JobStore, fingerprint_job

        store = JobStore(self.db_path)
        first = Job(
            source="boss",
            company="Example AI",
            title="Computer Vision Engineer",
            city="Shanghai",
            salary="20k-30k",
            jd="Build perception systems",
            url="https://example.test/jobs/1",
        )
        second = Job(
            source="boss",
            company="Example AI",
            title="Computer Vision Engineer",
            city="Shanghai",
            salary="99k-100k",
            jd="Duplicate listing should not overwrite existing details",
            url="https://example.test/jobs/duplicate",
        )

        self.assertEqual(first.id, fingerprint_job("boss", "Example AI", "Computer Vision Engineer", "Shanghai"))

        store.upsert(first, seen_at="2026-06-09T08:00:00+00:00")
        store.upsert(second, seen_at="2026-06-09T09:30:00+00:00")

        rows = store.list_all()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].salary, "20k-30k")
        self.assertEqual(rows[0].jd, "Build perception systems")
        self.assertEqual(rows[0].first_seen, "2026-06-09T08:00:00+00:00")
        self.assertEqual(rows[0].last_seen, "2026-06-09T09:30:00+00:00")

    def test_uncommented_comments_starred_defaults_and_today_query(self) -> None:
        from jobhunt.storage.db import Job, JobStore

        store = JobStore(self.db_path)
        fresh = Job(source="nowcoder", company="Robotics Co", title="ML Engineer", city="Beijing")
        commented = Job(
            source="liepin",
            company="Vision Lab",
            title="Algorithm Engineer",
            city="Shenzhen",
            ai_comment="亮点:方向匹配;风险:加班未知",
            starred=True,
            status="待看",
        )

        store.upsert(fresh, seen_at="2026-06-09T10:00:00+00:00")
        store.upsert(commented, seen_at="2026-06-08T10:00:00+00:00")

        uncommented = store.get_uncommented()
        self.assertEqual([job.id for job in uncommented], [fresh.id])
        self.assertFalse(uncommented[0].starred)
        self.assertEqual(uncommented[0].status, "待看")

        store.set_comment(fresh.id, "亮点:技能匹配;风险:薪资未明")
        self.assertEqual(store.get_uncommented(), [])

        starred = store.get_starred()
        self.assertEqual([job.id for job in starred], [commented.id])

        today_new = store.get_today_new("2026-06-09")
        self.assertEqual([job.id for job in today_new], [fresh.id])

    def test_database_uses_sqlite_wal_mode(self) -> None:
        from jobhunt.storage.db import JobStore

        store = JobStore(self.db_path)

        self.assertEqual(store.journal_mode(), "wal")


if __name__ == "__main__":
    unittest.main()
