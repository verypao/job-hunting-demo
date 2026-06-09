from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from jobhunt.scrapers.base import RawJob
from jobhunt.storage.db import Job


ALIASES: dict[str, dict[str, tuple[str, ...]]] = {
    "boss": {
        "title": ("title", "job_name", "jobName"),
        "company": ("company", "brand_name", "brandName"),
        "city": ("city", "city_name", "cityName"),
        "salary": ("salary", "salary_desc", "salaryDesc"),
        "jd": ("jd", "job_desc", "jobDesc", "description"),
        "url": ("url", "detail_url", "detailUrl"),
    },
    "nowcoder": {
        "title": ("title", "name", "job_name"),
        "company": ("company", "company_name", "companyName"),
        "city": ("city", "work_city", "workCity"),
        "salary": ("salary",),
        "jd": ("jd", "job_description", "jobDescription", "description"),
        "url": ("url", "detail_url", "detailUrl"),
    },
    "liepin": {
        "title": ("title", "job_title"),
        "company": ("company", "company_name"),
        "city": ("city", "city_name"),
        "salary": ("salary", "salary_desc"),
        "jd": ("jd", "job_intro", "jobIntro", "description"),
        "url": ("url", "link", "detail_url"),
    },
}

COMMON_ALIASES: dict[str, tuple[str, ...]] = {
    "title": ("title", "name", "job_name"),
    "company": ("company", "company_name", "brand_name"),
    "city": ("city", "work_city", "city_name"),
    "salary": ("salary", "salary_desc"),
    "jd": ("jd", "description", "job_desc", "job_intro"),
    "url": ("url", "link", "detail_url"),
}


def normalize(raw_job: RawJob) -> Job:
    payload = raw_job.payload or {}
    return Job(
        source=_clean(raw_job.source),
        title=_field(raw_job, payload, "title"),
        company=_field(raw_job, payload, "company"),
        city=_field(raw_job, payload, "city"),
        salary=_field(raw_job, payload, "salary"),
        jd=_field(raw_job, payload, "jd"),
        url=_field(raw_job, payload, "url"),
    )


def _field(raw_job: RawJob, payload: Mapping[str, Any], field_name: str) -> str:
    direct = _clean(getattr(raw_job, field_name))
    if direct:
        return direct

    source_aliases = ALIASES.get(raw_job.source, {}).get(field_name, ())
    for key in (*source_aliases, *COMMON_ALIASES[field_name]):
        value = _clean(payload.get(key, ""))
        if value:
            return value
    return ""


def _clean(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()
