from __future__ import annotations

import click
from rich.console import Console

from jobhunt import __version__


console = Console()


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(version=__version__, prog_name="jobhunt")
def main() -> None:
    """Crawl job listings, enrich them with AI comments, and sync results."""


@main.command()
def crawl() -> None:
    """Fetch jobs from configured sites and store normalized results."""
    console.print("crawl command is not implemented yet.")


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
