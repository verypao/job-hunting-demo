from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import requests

from jobhunt.config import Settings
from jobhunt.storage.db import Job, JobStore


JOB_ID_FIELD = "岗位ID"
STAR_FIELD = "星标"


class BitableClient(Protocol):
    def exists(self, job_id: str) -> bool:
        ...

    def create(self, job: Job) -> None:
        ...

    def iter_stars(self) -> dict[str, bool]:
        ...


@dataclass(slots=True)
class SyncResult:
    pushed: int = 0
    unchanged: int = 0
    pulled: int = 0
    skipped: bool = False
    errors: dict[str, str] | None = None

    def __post_init__(self) -> None:
        if self.errors is None:
            self.errors = {}


class FeishuSync:
    def __init__(self, settings: Settings, client: BitableClient | None = None) -> None:
        self.settings = settings
        self.client = client or _FeishuRestClient(settings)

    @property
    def configured(self) -> bool:
        return all(
            (
                self.settings.feishu_app_id,
                self.settings.feishu_app_secret,
                self.settings.feishu_app_token,
                self.settings.feishu_table_id,
            )
        )

    def push(self, store: JobStore) -> SyncResult:
        if not self.configured:
            return SyncResult(skipped=True)

        result = SyncResult()
        for job in store.list_all():
            if not job.ai_comment:
                continue
            try:
                if self.client.exists(job.id):
                    result.unchanged += 1
                    continue
                self.client.create(job)
                result.pushed += 1
            except Exception as exc:
                result.errors[job.id] = str(exc)
        return result

    def pull(self, store: JobStore) -> SyncResult:
        if not self.configured:
            return SyncResult(skipped=True)

        result = SyncResult()
        try:
            stars = self.client.iter_stars()
        except Exception as exc:
            result.errors["pull"] = str(exc)
            return result

        for job_id, starred in stars.items():
            store.set_starred(job_id, starred)
            result.pulled += 1
        return result


def export_starred(store: JobStore, output_path: str | Path) -> None:
    lines = ["# Starred Jobs", ""]
    for job in store.get_starred():
        lines.append(f"- [{job.source}] {job.title} / {job.company} / {job.city} / {job.salary}")
        if job.url:
            lines.append(f"  - {job.url}")
        if job.ai_comment:
            lines.append(f"  - {job.ai_comment}")
    Path(output_path).write_text("\n".join(lines) + "\n", encoding="utf-8")


class _FeishuRestClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._tenant_token = ""
        self._records_by_job_id: dict[str, dict[str, object]] | None = None

    def exists(self, job_id: str) -> bool:
        return job_id in self._records()

    def create(self, job: Job) -> None:
        url = self._records_url()
        response = requests.post(
            url,
            headers=self._headers(),
            json={"fields": _job_fields(job)},
            timeout=20,
        )
        response.raise_for_status()
        self._records_by_job_id = None

    def iter_stars(self) -> dict[str, bool]:
        stars: dict[str, bool] = {}
        for job_id, record in self._records().items():
            fields = record.get("fields", {})
            if isinstance(fields, dict):
                stars[job_id] = bool(fields.get(STAR_FIELD, False))
        return stars

    def _records(self) -> dict[str, dict[str, object]]:
        if self._records_by_job_id is not None:
            return self._records_by_job_id

        records: dict[str, dict[str, object]] = {}
        page_token = ""
        while True:
            params = {"page_size": 500}
            if page_token:
                params["page_token"] = page_token
            response = requests.get(self._records_url(), headers=self._headers(), params=params, timeout=20)
            response.raise_for_status()
            payload = response.json().get("data", {})
            for record in payload.get("items", []):
                fields = record.get("fields", {})
                job_id = fields.get(JOB_ID_FIELD, "") if isinstance(fields, dict) else ""
                if job_id:
                    records[str(job_id)] = record
            if not payload.get("has_more"):
                break
            page_token = payload.get("page_token", "")
        self._records_by_job_id = records
        return records

    def _tenant_access_token(self) -> str:
        if self._tenant_token:
            return self._tenant_token
        response = requests.post(
            "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
            json={"app_id": self.settings.feishu_app_id, "app_secret": self.settings.feishu_app_secret},
            timeout=20,
        )
        response.raise_for_status()
        self._tenant_token = str(response.json()["tenant_access_token"])
        return self._tenant_token

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._tenant_access_token()}"}

    def _records_url(self) -> str:
        return (
            "https://open.feishu.cn/open-apis/bitable/v1/apps/"
            f"{self.settings.feishu_app_token}/tables/{self.settings.feishu_table_id}/records"
        )


def _job_fields(job: Job) -> dict[str, object]:
    return {
        JOB_ID_FIELD: job.id,
        "职位": job.title,
        "公司": job.company,
        "城市": job.city,
        "薪资": job.salary,
        "来源": job.source,
        "链接": job.url,
        "AI点评": job.ai_comment,
        STAR_FIELD: job.starred,
        "状态": job.status,
        "首次发现时间": job.first_seen,
    }
