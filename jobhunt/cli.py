from __future__ import annotations

from pathlib import Path

import click
from rich.console import Console

from jobhunt import __version__
from jobhunt.config import load_settings
from jobhunt.pipeline.crawl import crawl_jobs
from jobhunt.scrapers.boss import BossScraper
from jobhunt.scrapers.liepin import LiepinScraper
from jobhunt.scrapers.nowcoder import NowcoderScraper
from jobhunt.storage.db import JobStore


console = Console()
SITE_FACTORIES = {
    "boss": BossScraper,
    "nowcoder": NowcoderScraper,
    "liepin": LiepinScraper,
}


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(version=__version__, prog_name="jobhunt")
def main() -> None:
    """Crawl job listings, enrich them with AI comments, and sync results."""


@main.command()
@click.option("--site", "sites", multiple=True, type=click.Choice(tuple(SITE_FACTORIES)))
@click.option("--keyword", "keywords", multiple=True, help="Search keyword; defaults to config values.")
@click.option("--city", "cities", multiple=True, help="Search city; defaults to config values.")
@click.option("--pages", type=click.IntRange(1, 10), default=None, help="Pages per site.")
@click.option("--database-path", type=click.Path(path_type=Path), default=None, help="SQLite database path.")
def crawl(
    sites: tuple[str, ...],
    keywords: tuple[str, ...],
    cities: tuple[str, ...],
    pages: int | None,
    database_path: Path | None,
) -> None:
    """Fetch jobs from configured sites and store normalized results."""
    settings = load_settings()
    selected_sites = sites or tuple(SITE_FACTORIES)
    store = JobStore(database_path or settings.database_path)
    scrapers = {site: SITE_FACTORIES[site]() for site in selected_sites}
    result = crawl_jobs(
        scrapers=scrapers,
        store=store,
        keywords=keywords or tuple(settings.search_keywords),
        cities=cities or tuple(settings.cities),
        pages=pages or settings.pages_per_site,
        console=console,
    )
    console.print(f"crawl completed fetched={result.fetched} stored={result.stored} errors={len(result.errors or {})}")


@main.command()
def enrich() -> None:
    """Generate one-line AI comments for uncommented jobs."""
    console.print("enrich command is not implemented yet.")


@main.command()
def sync() -> None:
    """Synchronize reviewed jobs with Feishu Bitable when credentials exist."""
    console.print("sync command is not implemented yet.")


@main.command()
def run() -> None:
    """Run crawl, enrich, and optional sync in sequence."""
    console.print("run command is not implemented yet.")
