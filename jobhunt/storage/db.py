from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def fingerprint_job(source: str, company: str, title: str, city: str) -> str:
    raw = f"{source}{company}{title}{city}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


@dataclass(slots=True)
class Job:
    source: str
    company: str
    title: str
    city: str
    salary: str = ""
    jd: str = ""
    url: str = ""
    ai_comment: str = ""
    starred: bool = False
    status: str = "待看"
    first_seen: str = ""
    last_seen: str = ""
    id: str = ""

    def __post_init__(self) -> None:
        if not self.id:
            self.id = fingerprint_job(self.source, self.company, self.title, self.city)
        self.starred = bool(self.starred)


class JobStore:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.db_path)
        self._closed = False
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA foreign_keys=ON")
        self._create_schema()

    def _create_schema(self) -> None:
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                source TEXT NOT NULL,
                title TEXT NOT NULL,
                company TEXT NOT NULL,
                city TEXT NOT NULL,
                salary TEXT NOT NULL DEFAULT '',
                jd TEXT NOT NULL DEFAULT '',
                url TEXT NOT NULL DEFAULT '',
                ai_comment TEXT NOT NULL DEFAULT '',
                starred INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT '待看',
                first_seen TEXT NOT NULL,
                last_seen TEXT NOT NULL
            )
            """
        )
        self.connection.commit()

    def journal_mode(self) -> str:
        row = self.connection.execute("PRAGMA journal_mode").fetchone()
        return str(row[0]).lower()

    def upsert(self, job: Job, seen_at: str | None = None) -> None:
        timestamp = seen_at or _utc_now()
        first_seen = job.first_seen or timestamp
        last_seen = timestamp
        with self.connection:
            self.connection.execute(
                """
                INSERT INTO jobs (
                    id, source, title, company, city, salary, jd, url,
                    ai_comment, starred, status, first_seen, last_seen
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    last_seen = excluded.last_seen
                """,
                (
                    job.id,
                    job.source,
                    job.title,
                    job.company,
                    job.city,
                    job.salary,
                    job.jd,
                    job.url,
                    job.ai_comment,
                    int(job.starred),
                    job.status,
                    first_seen,
                    last_seen,
                ),
            )

    def get(self, job_id: str) -> Job | None:
        row = self.connection.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return _row_to_job(row) if row else None

    def list_all(self) -> list[Job]:
        rows = self.connection.execute("SELECT * FROM jobs ORDER BY first_seen ASC, id ASC").fetchall()
        return [_row_to_job(row) for row in rows]

    def get_uncommented(self) -> list[Job]:
        rows = self.connection.execute(
            """
            SELECT * FROM jobs
            WHERE ai_comment = ''
            ORDER BY first_seen ASC, id ASC
            """
        ).fetchall()
        return [_row_to_job(row) for row in rows]

    def set_comment(self, job_id: str, comment: str) -> None:
        with self.connection:
            self.connection.execute(
                "UPDATE jobs SET ai_comment = ? WHERE id = ?",
                (comment, job_id),
            )

    def set_starred(self, job_id: str, starred: bool) -> None:
        with self.connection:
            self.connection.execute(
                "UPDATE jobs SET starred = ? WHERE id = ?",
                (int(starred), job_id),
            )

    def get_starred(self) -> list[Job]:
        rows = self.connection.execute(
            """
            SELECT * FROM jobs
            WHERE starred = 1
            ORDER BY last_seen DESC, id ASC
            """
        ).fetchall()
        return [_row_to_job(row) for row in rows]

    def get_today_new(self, day: str | None = None) -> list[Job]:
        target_day = day or datetime.now(timezone.utc).date().isoformat()
        rows = self.connection.execute(
            """
            SELECT * FROM jobs
            WHERE substr(first_seen, 1, 10) = ?
            ORDER BY first_seen ASC, id ASC
            """,
            (target_day,),
        ).fetchall()
        return [_row_to_job(row) for row in rows]

    def close(self) -> None:
        if not self._closed:
            self.connection.close()
            self._closed = True

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass


def _row_to_job(row: sqlite3.Row | dict[str, Any]) -> Job:
    return Job(
        id=row["id"],
        source=row["source"],
        title=row["title"],
        company=row["company"],
        city=row["city"],
        salary=row["salary"],
        jd=row["jd"],
        url=row["url"],
        ai_comment=row["ai_comment"],
        starred=bool(row["starred"]),
        status=row["status"],
        first_seen=row["first_seen"],
        last_seen=row["last_seen"],
    )


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
