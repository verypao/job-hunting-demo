from jobhunt.scrapers.base import BaseScraper, RawJob
from jobhunt.scrapers.boss import BossScraper, parse_boss_html
from jobhunt.scrapers.liepin import LiepinScraper, parse_liepin_html
from jobhunt.scrapers.nowcoder import NowcoderScraper, parse_nowcoder_html

__all__ = [
    "BaseScraper",
    "BossScraper",
    "LiepinScraper",
    "NowcoderScraper",
    "RawJob",
    "parse_boss_html",
    "parse_liepin_html",
    "parse_nowcoder_html",
]
