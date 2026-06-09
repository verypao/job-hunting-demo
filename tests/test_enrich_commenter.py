import tempfile
import unittest
from pathlib import Path

from click.testing import CliRunner

from jobhunt.storage.db import Job, JobStore


class _Message:
    def __init__(self, content: str) -> None:
        self.content = content


class _Choice:
    def __init__(self, content: str) -> None:
        self.message = _Message(content)


class _Response:
    def __init__(self, content: str) -> None:
        self.choices = [_Choice(content)]


class _FakeCompletions:
    def __init__(self, content: str) -> None:
        self.content = content
        self.calls: list[dict[str, object]] = []

    def create(self, **kwargs: object) -> _Response:
        self.calls.append(kwargs)
        return _Response(self.content)


class _FakeClient:
    def __init__(self, content: str = "亮点:方向匹配;风险:薪资未知") -> None:
        self.chat = type("Chat", (), {"completions": _FakeCompletions(content)})()


class _FlakyCommenter:
    def comment(self, job: Job) -> str:
        if job.company == "Fail Co":
            raise TimeoutError("llm timeout")
        return f"亮点:{job.title};风险:未知"


class EnrichCommenterTests(unittest.TestCase):
    def test_commenter_injects_profile_and_job_context_into_openai_compatible_call(self) -> None:
        from jobhunt.config import Settings
        from jobhunt.enrich.commenter import OpenAICommenter

        client = _FakeClient()
        commenter = OpenAICommenter(
            settings=Settings(llm_api_key="test-key", llm_base_url="https://llm.example/v1", llm_model="mock-model"),
            profile_text="AI/CV/具身智能方向",
            client=client,
        )
        job = Job(source="boss", company="Vision Co", title="CV Engineer", city="上海", jd="训练视觉模型")

        comment = commenter.comment(job)

        self.assertEqual(comment, "亮点:方向匹配;风险:薪资未知")
        call = client.chat.completions.calls[0]
        self.assertEqual(call["model"], "mock-model")
        messages = call["messages"]
        prompt = "\n".join(message["content"] for message in messages)
        self.assertIn("AI/CV/具身智能方向", prompt)
        self.assertIn("CV Engineer", prompt)
        self.assertIn("亮点", prompt)
        self.assertIn("风险", prompt)

    def test_enrich_uncommented_updates_empty_comments_and_leaves_failures_for_retry(self) -> None:
        from jobhunt.enrich.commenter import enrich_uncommented

        tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(tempdir.cleanup)
        store = JobStore(Path(tempdir.name) / "jobs.sqlite")
        ok = Job(source="boss", company="OK Co", title="ML Engineer", city="北京")
        fail = Job(source="boss", company="Fail Co", title="CV Engineer", city="上海")
        existing = Job(
            source="liepin",
            company="Done Co",
            title="Robotics",
            city="深圳",
            ai_comment="亮点:已完成;风险:无",
        )
        for job in (ok, fail, existing):
            store.upsert(job, seen_at="2026-06-09T12:00:00+00:00")

        result = enrich_uncommented(store, _FlakyCommenter())

        self.assertEqual(result.processed, 2)
        self.assertEqual(result.commented, 1)
        self.assertEqual(result.skipped, 1)
        self.assertEqual(store.get(ok.id).ai_comment, "亮点:ML Engineer;风险:未知")
        self.assertEqual(store.get(fail.id).ai_comment, "")
        self.assertEqual(store.get(existing.id).ai_comment, "亮点:已完成;风险:无")

    def test_enrich_cli_help_exposes_database_and_limit_options(self) -> None:
        from jobhunt.cli import main

        result = CliRunner().invoke(main, ["enrich", "--help"])

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("--database-path", result.output)
        self.assertIn("--limit", result.output)


if __name__ == "__main__":
    unittest.main()
