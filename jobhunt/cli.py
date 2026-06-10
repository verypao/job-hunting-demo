from __future__ import annotations

from pathlib import Path

import click
from rich.console import Console

from jobhunt import __version__
from jobhunt.config import load_profile, load_settings
from jobhunt.diagnostics import dependency_report
from jobhunt.enrich.commenter import MissingLLMConfig, OpenAICommenter, RuntimeDependencyError, enrich_uncommented
from jobhunt.pipeline.crawl import crawl_jobs
from jobhunt.pipeline.run import run_steps
from jobhunt.scrapers.boss import BossScraper
from jobhunt.scrapers.liepin import LiepinScraper
from jobhunt.scrapers.nowcoder import NowcoderScraper
from jobhunt.storage.db import JobStore
from jobhunt.sync.feishu import FeishuSync, export_starred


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
@click.option("--site", "sites", multiple=True, type=click.Choice(tuple(SITE_FACTORIES)))
@click.option("--keyword", "keywords", multiple=True, help="Search keyword; defaults to config values.")
@click.option("--city", "cities", multiple=True, help="Search city; defaults to config values.")
@click.option("--pages", type=click.IntRange(1, 10), default=None, help="Pages per site.")
@click.option("--database-path", type=click.Path(path_type=Path), default=None, help="SQLite database path.")
@click.option("--limit", type=click.IntRange(1), default=20, help="Maximum jobs to print.")
def search(
    sites: tuple[str, ...],
    keywords: tuple[str, ...],
    cities: tuple[str, ...],
    pages: int | None,
    database_path: Path | None,
    limit: int,
) -> None:
    """Fetch jobs and print matching local job details."""
    settings = load_settings()
    selected_sites = sites or tuple(SITE_FACTORIES)
    selected_keywords = keywords or tuple(settings.search_keywords)
    selected_cities = cities or tuple(settings.cities)
    store = JobStore(database_path or settings.database_path)
    result = crawl_jobs(
        scrapers={site: SITE_FACTORIES[site]() for site in selected_sites},
        store=store,
        keywords=selected_keywords,
        cities=selected_cities,
        pages=pages or settings.pages_per_site,
        console=console,
    )
    console.print(f"crawl completed fetched={result.fetched} stored={result.stored} errors={len(result.errors or {})}")
    jobs = _matching_jobs(store, selected_keywords, selected_cities, selected_sites)[:limit]
    if not jobs:
        console.print("no matching jobs found")
        return
    for index, job in enumerate(jobs, start=1):
        console.print(
            f"{index}. [{job.source}] {job.title} | {job.company} | {job.city} | {job.salary} | {job.url}"
        )


@main.command()
@click.option("--database-path", type=click.Path(path_type=Path), default=None, help="SQLite database path.")
@click.option("--limit", type=click.IntRange(1), default=None, help="Maximum uncommented jobs to enrich.")
def enrich(database_path: Path | None, limit: int | None) -> None:
    """Generate one-line AI comments for uncommented jobs."""
    settings = load_settings()
    store = JobStore(database_path or settings.database_path)
    try:
        commenter = OpenAICommenter(settings=settings, profile_text=load_profile(settings))
    except (MissingLLMConfig, RuntimeDependencyError) as exc:
        console.print(f"enrich skipped: {exc}")
        return
    result = enrich_uncommented(store=store, commenter=commenter, limit=limit)
    console.print(
        f"enrich completed processed={result.processed} commented={result.commented} skipped={result.skipped}"
    )


@main.command()
@click.argument("direction", required=False, default="both", type=click.Choice(("push", "pull", "both")))
@click.option("--database-path", type=click.Path(path_type=Path), default=None, help="SQLite database path.")
def sync(direction: str, database_path: Path | None) -> None:
    """Synchronize reviewed jobs with Feishu Bitable when credentials exist."""
    settings = load_settings()
    store = JobStore(database_path or settings.database_path)
    syncer = FeishuSync(settings)
    results = []
    if direction in ("push", "both"):
        results.append(("push", syncer.push(store)))
    if direction in ("pull", "both"):
        results.append(("pull", syncer.pull(store)))
    for name, result in results:
        if result.skipped:
            console.print(f"sync {name} skipped: missing Feishu credentials")
        else:
            console.print(
                f"sync {name} completed pushed={result.pushed} unchanged={result.unchanged} "
                f"pulled={result.pulled} errors={len(result.errors or {})}"
            )


@main.command("export-starred")
@click.option("--database-path", type=click.Path(path_type=Path), default=None, help="SQLite database path.")
@click.option("--output", type=click.Path(path_type=Path), default=Path("starred_jobs.md"), help="Markdown output path.")
def export_starred_command(database_path: Path | None, output: Path) -> None:
    """Export locally starred jobs to a follow-up list."""
    settings = load_settings()
    export_starred(JobStore(database_path or settings.database_path), output)
    console.print(f"exported starred jobs to {output}")


@main.command()
def doctor() -> None:
    """Report runtime dependency availability for live smoke checks."""
    for name, available in dependency_report().items():
        console.print(f"{name}: {'ok' if available else 'missing'}")


def _matching_jobs(
    store: JobStore,
    keywords: tuple[str, ...],
    cities: tuple[str, ...],
    sites: tuple[str, ...],
) -> list:
    def matches_keyword(job: object) -> bool:
        text = " ".join(
            str(getattr(job, field, ""))
            for field in ("title", "company", "city", "salary", "jd", "url")
        )
        terms = [
            term
            for keyword in keywords
            for term in (keyword, *keyword.split())
            if term
        ]
        return not terms or any(term in text for term in terms)

    def matches_city(job: object) -> bool:
        city_text = str(getattr(job, "city", ""))
        return not cities or any(city in city_text for city in cities)

    def matches_site(job: object) -> bool:
        return not sites or str(getattr(job, "source", "")) in sites

    return [
        job
        for job in reversed(store.list_all())
        if matches_site(job) and matches_city(job) and matches_keyword(job)
    ]


@main.command()
@click.option("--site", "sites", multiple=True, type=click.Choice(tuple(SITE_FACTORIES)))
@click.option("--keyword", "keywords", multiple=True, help="Search keyword; defaults to config values.")
@click.option("--city", "cities", multiple=True, help="Search city; defaults to config values.")
@click.option("--pages", type=click.IntRange(1, 10), default=None, help="Pages per site.")
@click.option("--database-path", type=click.Path(path_type=Path), default=None, help="SQLite database path.")
@click.option("--skip-sync", is_flag=True, help="Run crawl and enrich without Feishu sync.")
def run(
    sites: tuple[str, ...],
    keywords: tuple[str, ...],
    cities: tuple[str, ...],
    pages: int | None,
    database_path: Path | None,
    skip_sync: bool,
) -> None:
    """Run crawl, enrich, and optional sync in sequence."""
    settings = load_settings()
    store = JobStore(database_path or settings.database_path)
    selected_sites = sites or tuple(SITE_FACTORIES)

    def crawl_step() -> str:
        result = crawl_jobs(
            scrapers={site: SITE_FACTORIES[site]() for site in selected_sites},
            store=store,
            keywords=keywords or tuple(settings.search_keywords),
            cities=cities or tuple(settings.cities),
            pages=pages or settings.pages_per_site,
            console=console,
        )
        return f"crawl completed fetched={result.fetched} stored={result.stored} errors={len(result.errors or {})}"

    def enrich_step() -> str:
        try:
            commenter = OpenAICommenter(settings=settings, profile_text=load_profile(settings))
        except (MissingLLMConfig, RuntimeDependencyError) as exc:
            return f"enrich skipped: {exc}"
        result = enrich_uncommented(store=store, commenter=commenter)
        return f"enrich completed processed={result.processed} commented={result.commented} skipped={result.skipped}"

    def sync_step() -> str:
        if skip_sync:
            return "sync skipped by --skip-sync"
        syncer = FeishuSync(settings)
        push = syncer.push(store)
        pull = syncer.pull(store)
        if push.skipped or pull.skipped:
            return "sync push skipped: missing Feishu credentials; sync pull skipped: missing Feishu credentials"
        return (
            f"sync completed pushed={push.pushed} unchanged={push.unchanged} pulled={pull.pulled} "
            f"errors={len(push.errors or {}) + len(pull.errors or {})}"
        )

    results = run_steps([("crawl", crawl_step), ("enrich", enrich_step), ("sync", sync_step)], console=console)
    for result in results:
        console.print(result.message)
    console.print(
        f"run completed ok={sum(1 for result in results if result.ok)} "
        f"failed={sum(1 for result in results if not result.ok)}"
    )
