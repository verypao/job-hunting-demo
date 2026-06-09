import unittest
from pathlib import Path


class FixtureProvenanceTests(unittest.TestCase):
    def test_fixture_directories_separate_synthetic_samples_from_real_snapshots(self) -> None:
        synthetic_dir = Path("tests/fixtures/synthetic_html")
        real_snapshot_readme = Path("tests/fixtures/real_snapshots/README.md")

        self.assertTrue(synthetic_dir.is_dir())
        self.assertTrue((synthetic_dir / "boss.html").is_file())
        self.assertTrue(real_snapshot_readme.is_file())
        readme = real_snapshot_readme.read_text("utf-8")
        self.assertIn("real site", readme.lower())
        self.assertIn("not committed", readme.lower())

    def test_parser_tests_reference_synthetic_fixtures_explicitly(self) -> None:
        test_text = "\n".join(
            [
                Path("tests/test_normalize.py").read_text("utf-8"),
                Path("tests/test_boss_scraper.py").read_text("utf-8"),
                Path("tests/test_nowcoder_scraper.py").read_text("utf-8"),
                Path("tests/test_liepin_scraper.py").read_text("utf-8"),
            ]
        )

        self.assertIn("synthetic_html", test_text)
        self.assertNotIn('fixtures\" / \"html', test_text)


if __name__ == "__main__":
    unittest.main()
