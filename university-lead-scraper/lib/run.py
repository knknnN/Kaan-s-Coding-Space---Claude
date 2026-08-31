"""Reusable scrape pipeline shared by the CLI and the local web UI.

Extracted out of scraper.py so both entrypoints call the exact same logic
instead of drifting apart.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from dataclasses import dataclass, field

from .config import Config
from .fetcher import Fetcher
from .search import find_official_site
from .crawler import Crawler
from .exporter import export_to_excel


def slugify(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-zA-Z0-9]+", "_", normalized).strip("_").lower()


@dataclass
class ScrapeResult:
    university: str
    homepage: str
    output_path: str
    pages_visited: int
    priority_count: int
    staff_count: int
    total_count: int
    errors: list[tuple[str, str]] = field(default_factory=list)
    error_log_path: str | None = None


class ScrapeError(Exception):
    """Raised when the university's site can't be resolved or crawled."""


def run_scrape(
    university: str,
    output: str | None = None,
    proxy: str | None = None,
    force: bool = False,
    priority_only: bool = False,
    delay: float = 2.0,
    max_pages: int = 40,
    config_path: str | None = None,
    log=lambda msg: None,
    on_page_done=lambda url, status: None,
) -> ScrapeResult:
    """Runs the full find-site -> crawl -> parse -> export pipeline.

    `log` receives free-text status lines; `on_page_done(url, status)` fires
    after each page fetch so a caller (CLI progress bar, web UI poller) can
    track progress without depending on rich/console specifics.
    """
    config = Config(config_path)

    log(f"Resolving official website for '{university}'...")
    homepage = find_official_site(university, log=log)
    if not homepage:
        raise ScrapeError(
            f"Could not resolve an official website for '{university}'. "
            "Try the exact Turkish official name, or add it to config.yaml "
            "under university_overrides."
        )
    log(f"Found official site: {homepage}")

    fetcher = Fetcher(delay=delay, force=force, proxy=proxy, logger=log)
    crawler = Crawler(
        fetcher=fetcher, config=config, university=university,
        max_pages=max_pages, priority_only=priority_only, logger=log,
    )

    try:
        all_contacts = crawler.crawl(homepage, on_page_done=on_page_done)
    finally:
        fetcher.close()

    priority = [c for c in all_contacts if c.is_priority()]
    staff = [c for c in all_contacts if not c.is_priority()]

    output_path = output or f"{slugify(university)}_leads.xlsx"
    export_to_excel(
        university=university,
        priority_contacts=priority,
        staff_contacts=staff,
        pages_visited=len(crawler.visited),
        errors=len(crawler.errors),
        output_path=output_path,
    )

    error_log_path = None
    if crawler.errors:
        error_log_path = str(Path(output_path).with_suffix(".errors.log"))
        with open(error_log_path, "w", encoding="utf-8") as f:
            for url, reason in crawler.errors:
                f.write(f"{url}\t{reason}\n")
        log(f"Failed URLs logged to: {error_log_path}")

    return ScrapeResult(
        university=university,
        homepage=homepage,
        output_path=output_path,
        pages_visited=len(crawler.visited),
        priority_count=len(priority),
        staff_count=len(staff),
        total_count=len(all_contacts),
        errors=crawler.errors,
        error_log_path=error_log_path,
    )
