import inspect
import unittest
from html.parser import HTMLParser
from pathlib import Path


FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures" / "synthetic_html"


class _JobCardParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.payload: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "article":
            return
        attrs_dict = {name: value or "" for name, value in attrs}
        if "job-card" not in attrs_dict.get("class", ""):
            return
        self.payload = {
            name.removeprefix("data-").replace("-", "_"): value
            for name, value in attrs_dict.items()
            if name.startswith("data-")
        }


def _payload_from_fixture(source: str) -> dict[str, str]:
    parser = _JobCardParser()
    parser.feed((FIXTURE_DIR / f"{source}.html").read_text("utf-8"))
    return parser.payload


class NormalizeTests(unittest.TestCase):
    def test_base_scraper_fetch_contract_is_keyword_city_pages_to_raw_jobs(self) -> None:
        from jobhunt.scrapers.base import BaseScraper

        signature = inspect.signature(BaseScraper.fetch)

        self.assertEqual(list(signature.parameters), ["self", "keyword", "city", "pages"])
        self.assertEqual(str(signature.return_annotation), "list[RawJob]")

    def test_normalize_synthetic_html_samples_to_job_fields(self) -> None:
        from jobhunt.pipeline.normalize import normalize
        from jobhunt.scrapers.base import RawJob

        expected = {
            "boss": ("Computer Vision Engineer", "Example AI", "上海", "25k-35k"),
            "nowcoder": ("AI算法工程师", "牛客科技", "北京", "20k-30k"),
            "liepin": ("具身智能算法专家", "猎聘机器人", "深圳", "40k-60k"),
        }

        for source, fields in expected.items():
            with self.subTest(source=source):
                job = normalize(RawJob(source=source, payload=_payload_from_fixture(source)))

                self.assertEqual((job.title, job.company, job.city, job.salary), fields)
                self.assertEqual(job.source, source)
                self.assertTrue(job.jd)
                self.assertTrue(job.url.startswith("https://"))

    def test_normalize_missing_fields_safely_degrades_to_empty_strings(self) -> None:
        from jobhunt.pipeline.normalize import normalize
        from jobhunt.scrapers.base import RawJob

        job = normalize(RawJob(source="boss", payload={"job_name": "Only title"}))

        self.assertEqual(job.title, "Only title")
        self.assertEqual(job.company, "")
        self.assertEqual(job.city, "")
        self.assertEqual(job.salary, "")
        self.assertEqual(job.jd, "")
        self.assertEqual(job.url, "")


if __name__ == "__main__":
    unittest.main()
