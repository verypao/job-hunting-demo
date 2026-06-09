from __future__ import annotations

import importlib.util
from dataclasses import dataclass
from typing import Protocol

from jobhunt.config import Settings
from jobhunt.storage.db import Job, JobStore


class Commenter(Protocol):
    def comment(self, job: Job) -> str:
        ...


@dataclass(slots=True)
class EnrichResult:
    processed: int = 0
    commented: int = 0
    skipped: int = 0
    errors: dict[str, str] | None = None

    def __post_init__(self) -> None:
        if self.errors is None:
            self.errors = {}


class MissingLLMConfig(RuntimeError):
    pass


class RuntimeDependencyError(RuntimeError):
    pass


class OpenAICommenter:
    def __init__(self, settings: Settings, profile_text: str, client: object | None = None) -> None:
        self.settings = settings
        self.profile_text = profile_text
        self.client = client or self._build_client(settings)

    def comment(self, job: Job) -> str:
        response = self.client.chat.completions.create(
            model=self.settings.llm_model,
            messages=[
                {
                    "role": "system",
                    "content": "你是求职岗位筛选助手。只输出一句话，格式必须是：亮点:xxx;风险:xxx。",
                },
                {"role": "user", "content": self._prompt(job)},
            ],
            timeout=30,
        )
        content = response.choices[0].message.content
        return _one_line(str(content))

    def _prompt(self, job: Job) -> str:
        return (
            f"用户背景:\n{self.profile_text}\n\n"
            f"岗位来源:{job.source}\n"
            f"职位:{job.title}\n"
            f"公司:{job.company}\n"
            f"城市:{job.city}\n"
            f"薪资:{job.salary}\n"
            f"JD:{job.jd}\n\n"
            "请基于用户背景输出一句话点评，必须包含亮点和风险。"
        )

    @staticmethod
    def _build_client(settings: Settings) -> object:
        if not settings.llm_api_key:
            raise MissingLLMConfig("JOBHUNT_LLM_API_KEY is not configured")
        if importlib.util.find_spec("openai") is None:
            raise RuntimeDependencyError("openai package is not installed; install project dependencies before real LLM smoke")
        from openai import OpenAI

        return OpenAI(api_key=settings.llm_api_key, base_url=settings.llm_base_url)


def enrich_uncommented(store: JobStore, commenter: Commenter, limit: int | None = None) -> EnrichResult:
    result = EnrichResult()
    jobs = store.get_uncommented()
    if limit is not None:
        jobs = jobs[:limit]

    for job in jobs:
        result.processed += 1
        try:
            comment = commenter.comment(job)
        except Exception as exc:
            result.skipped += 1
            result.errors[job.id] = str(exc)
            continue
        if not comment:
            result.skipped += 1
            continue
        store.set_comment(job.id, comment)
        result.commented += 1

    return result


def _one_line(text: str) -> str:
    return " ".join(text.split())
