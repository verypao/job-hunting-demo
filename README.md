# Job Hunting Demo

A Python CLI tool for collecting job postings from Boss Zhipin, Nowcoder, and Liepin, storing them in SQLite, enriching them with AI comments, and optionally syncing selected results to Feishu Bitable.

## Overview

This project is a lightweight job intelligence pipeline for internship and job hunting workflows. It helps reduce repetitive manual work such as searching different job sites, copying job descriptions, deduplicating similar roles, and preparing a follow-up list.

The current implementation focuses on a local-first CLI workflow:

1. Crawl job postings from supported sites.
2. Normalize different site fields into one unified job model.
3. Deduplicate and persist results in SQLite.
4. Generate short AI comments for new jobs when an OpenAI-compatible API is configured.
5. Optionally sync reviewed jobs with Feishu Bitable.

## Features

- Multi-site crawler structure for Boss Zhipin, Nowcoder, and Liepin.
- Boss Zhipin live search support through DrissionPage and a logged-in Chrome session.
- Unified `Job` data model with title, company, city, salary, JD, URL, source, timestamps, AI comment, and starred status.
- SQLite storage with WAL mode and deterministic job fingerprints for deduplication.
- CLI commands for crawling, searching, enriching, syncing, exporting starred jobs, and checking runtime dependencies.
- Optional AI one-line comments using an OpenAI-compatible API.
- Optional Feishu Bitable integration for mobile-friendly job tracking.
- Pytest coverage for parsing, normalization, storage, diagnostics, and workflow behavior.

## Tech Stack

- Python 3.10+
- Click + Rich for CLI interaction
- DrissionPage for browser-controlled dynamic pages
- requests + BeautifulSoup4 for static pages
- SQLite for local persistence
- pydantic / pydantic-settings for configuration
- OpenAI-compatible SDK for AI comments
- lark-oapi for Feishu Bitable integration
- pytest for tests

## Project Structure

```text
jobhunt/
  cli.py                 # CLI entry points
  config.py              # Settings and profile loading
  diagnostics.py         # Runtime dependency checks
  scrapers/              # Boss, Nowcoder, Liepin crawlers
  pipeline/              # Crawl orchestration, normalization, dedup
  storage/               # SQLite persistence
  enrich/                # AI comment generation
  sync/                  # Feishu sync and starred export
tests/                   # Unit and workflow tests
config/profile.md        # Candidate background used by AI comments
docs/                    # Local run notes
scripts/                 # Windows helper scripts
```

## Installation

Create a local virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .[dev]
```

Check runtime dependencies:

```powershell
python -m jobhunt doctor
```

## Basic Usage

Crawl jobs from configured defaults:

```powershell
python -m jobhunt crawl
```

Search Boss Zhipin for specific roles:

```powershell
python -m jobhunt search --site boss --keyword "vla 推理加速 部署工程师" --city 深圳 --city 上海 --pages 3 --limit 10
```

Run the full local pipeline without Feishu sync:

```powershell
python -m jobhunt run --skip-sync
```

Generate AI comments for uncommented jobs:

```powershell
python -m jobhunt enrich --limit 20
```

Export locally starred jobs:

```powershell
python -m jobhunt export-starred
```

## Configuration

Configuration is loaded from defaults and an optional `.env` file. Sensitive values should stay local and must not be committed.

Useful environment variables:

```text
JOBHUNT_LLM_API_KEY=
JOBHUNT_LLM_BASE_URL=
JOBHUNT_LLM_MODEL=
JOBHUNT_FEISHU_APP_ID=
JOBHUNT_FEISHU_APP_SECRET=
JOBHUNT_FEISHU_APP_TOKEN=
JOBHUNT_FEISHU_TABLE_ID=
```

The repository includes `.env.example` as a template. Copy it to `.env` locally when needed:

```powershell
Copy-Item .env.example .env
```

## Testing

Run the test suite:

```powershell
python -m pytest
```

## Privacy Notes

The repository intentionally ignores local-only and sensitive files:

- `.env`
- `.venv/`
- `data/*.sqlite`
- `outputs/`
- `starred_jobs.md`
- `.claude/`
- `.codex/`

These files may contain API keys, local browser state, local databases, scraped job results, or personal workflow data.

## Roadmap

- Improve live-site parser robustness across more Boss Zhipin layouts.
- Add structured Excel export as a first-class CLI command.
- Expand Feishu Bitable push/pull coverage.
- Add richer AI scoring for job fit, risk, and resume matching.
- Add scheduled runs for low-frequency read-only job tracking.
