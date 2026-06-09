import subprocess
import sys
import tomllib
import unittest
from pathlib import Path

from pydantic import ValidationError


ROOT = Path(__file__).resolve().parents[1]


class ProjectSkeletonTests(unittest.TestCase):
    def test_module_help_runs_without_import_errors(self) -> None:
        result = subprocess.run(
            [sys.executable, "-m", "jobhunt", "--help"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Usage:", result.stdout)
        for command in ("crawl", "enrich", "sync", "run"):
            self.assertIn(command, result.stdout)

    def test_default_settings_validate_and_profile_is_readable(self) -> None:
        from jobhunt.config import Settings, load_profile, load_settings

        settings = load_settings()

        self.assertIsInstance(settings, Settings)
        self.assertGreaterEqual(len(settings.search_keywords), 1)
        self.assertGreaterEqual(len(settings.cities), 1)
        self.assertGreaterEqual(settings.pages_per_site, 1)
        self.assertLessEqual(settings.min_delay_seconds, settings.max_delay_seconds)
        self.assertEqual(settings.profile_path, Path("config/profile.md"))
        self.assertIn("OpenAI", settings.llm_base_url)
        self.assertEqual(settings.llm_api_key, "")
        self.assertTrue(load_profile(settings).strip())

    def test_invalid_settings_raise_clear_validation_error(self) -> None:
        from jobhunt.config import Settings

        with self.assertRaises(ValidationError) as raised:
            Settings(pages_per_site=0)

        message = str(raised.exception)
        self.assertIn("pages_per_site", message)

        with self.assertRaises(ValidationError) as raised:
            Settings(min_delay_seconds=8, max_delay_seconds=3)

        message = str(raised.exception)
        self.assertIn("max_delay_seconds", message)

    def test_dependency_manifest_matches_approved_stack(self) -> None:
        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))
        dependencies = "\n".join(pyproject["project"]["dependencies"]).lower()

        for package in (
            "click",
            "rich",
            "drissionpage",
            "requests",
            "beautifulsoup4",
            "pydantic",
            "pydantic-settings",
            "openai",
            "lark-oapi",
        ):
            self.assertIn(package, dependencies)

    def test_dotenv_is_ignored_and_example_documents_secret_placeholders(self) -> None:
        gitignore = (ROOT / ".gitignore").read_text("utf-8")
        env_example = (ROOT / ".env.example").read_text("utf-8")

        self.assertIn(".env", gitignore.splitlines())
        for name in ("JOBHUNT_LLM_API_KEY", "JOBHUNT_FEISHU_APP_SECRET"):
            self.assertIn(name, env_example)


if __name__ == "__main__":
    unittest.main()
