import unittest
from unittest.mock import patch

from click.testing import CliRunner


class RuntimeDiagnosticsTests(unittest.TestCase):
    def test_dependency_report_includes_openai_and_drissionpage_import_status(self) -> None:
        from jobhunt.diagnostics import dependency_report

        report = dependency_report()

        self.assertIn("openai", report)
        self.assertIn("DrissionPage", report)
        self.assertIsInstance(report["openai"], bool)
        self.assertIsInstance(report["DrissionPage"], bool)

    def test_doctor_cli_reports_dependency_status(self) -> None:
        from jobhunt.cli import main

        result = CliRunner().invoke(main, ["doctor"])

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("openai:", result.output)
        self.assertIn("DrissionPage:", result.output)

    def test_openai_commenter_reports_missing_openai_dependency_cleanly(self) -> None:
        from jobhunt.config import Settings
        from jobhunt.enrich.commenter import OpenAICommenter, RuntimeDependencyError

        with patch("importlib.util.find_spec", return_value=None):
            with self.assertRaises(RuntimeDependencyError) as raised:
                OpenAICommenter(settings=Settings(llm_api_key="test-key"), profile_text="profile")

        self.assertIn("openai", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
