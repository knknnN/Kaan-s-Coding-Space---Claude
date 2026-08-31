#!/usr/bin/env python3
"""
Turkish University Lead Scraper
================================
Collects B2B contact leads (deans, department heads, library directors,
rector's office, and academic staff) from a Turkish university's public
website and exports them to an Excel workbook.

Usage:
    python scraper.py "Dokuz Eylul Universitesi"
    python scraper.py "Ege Universitesi" --priority-only --delay 3
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn
from rich.table import Table

from lib.config import Config
from lib.fetcher import Fetcher
from lib.search import find_official_site
from lib.crawler import Crawler
from lib.exporter import export_to_excel

console = Console()


def slugify(name: str) -> str:
    import re
    import unicodedata
    normalized = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-zA-Z0-9]+", "_", normalized).strip("_").lower()


def parse_args():
    p = argparse.ArgumentParser(
        description="Scrape B2B contact leads from a Turkish university website."
    )
    p.add_argument("university", help='University name, e.g. "Dokuz Eylul Universitesi"')
    p.add_argument("--output", help="Custom output .xlsx filename")
    p.add_argument("--proxy", help="Optional proxy URL, e.g. http://user:pass@host:port")
    p.add_argument("--force", action="store_true", help="Bypass robots.txt")
    p.add_argument("--priority-only", action="store_true",
                    help="Only scrape priority contacts (dean/head/library/rector) - faster")
    p.add_argument("--delay", type=float, default=2.0, help="Base delay in seconds between requests")
    p.add_argument("--max-pages", type=int, default=40, help="Maximum pages to crawl")
    p.add_argument("--config", default=None, help="Path to config.yaml")
    p.add_argument("--verbose", action="store_true", help="Show detailed logs")
    return p.parse_args()


def main():
    args = parse_args()
    config = Config(args.config)

    verbose_log = (lambda msg: console.log(msg)) if args.verbose else (lambda msg: None)

    console.rule(f"[bold cyan]University Lead Scraper[/] — {args.university}")

    with console.status("[bold green]Resolving official website..."):
        homepage = find_official_site(args.university, log=verbose_log)

    if not homepage:
        console.print(
            f"[bold red]Could not resolve an official website for[/] '{args.university}'. "
            "Try passing a known name (e.g. the Turkish official name) or add it to "
            "config.yaml under a custom override."
        )
        sys.exit(1)

    console.print(f"[green]Found official site:[/] {homepage}")

    fetcher = Fetcher(delay=args.delay, force=args.force, proxy=args.proxy, logger=verbose_log)
    crawler = Crawler(
        fetcher=fetcher, config=config, university=args.university,
        max_pages=args.max_pages, priority_only=args.priority_only, logger=verbose_log,
    )

    all_contacts = []
    try:
        with Progress(
            SpinnerColumn(), TextColumn("[progress.description]{task.description}"),
            BarColumn(), TextColumn("{task.completed}/{task.total} pages"),
            TimeElapsedColumn(), console=console,
        ) as progress:
            task = progress.add_task("Crawling site", total=args.max_pages)

            def on_page_done(url, status):
                progress.update(task, advance=1, description=f"[cyan]Visited[/] {url[:70]}")

            all_contacts = crawler.crawl(homepage, on_page_done=on_page_done)
    finally:
        fetcher.close()

    priority = [c for c in all_contacts if c.is_priority()]
    staff = [c for c in all_contacts if not c.is_priority()]

    output_path = args.output or f"{slugify(args.university)}_leads.xlsx"
    export_to_excel(
        university=args.university,
        priority_contacts=priority,
        staff_contacts=staff,
        pages_visited=len(crawler.visited),
        errors=len(crawler.errors),
        output_path=output_path,
    )

    if crawler.errors:
        error_log_path = Path(output_path).with_suffix(".errors.log")
        with open(error_log_path, "w", encoding="utf-8") as f:
            for url, reason in crawler.errors:
                f.write(f"{url}\t{reason}\n")
        console.print(f"[yellow]Failed URLs logged to:[/] {error_log_path}")

    table = Table(title="Scrape Summary")
    table.add_column("Metric")
    table.add_column("Value", justify="right")
    table.add_row("Pages visited", str(len(crawler.visited)))
    table.add_row("Priority contacts", str(len(priority)))
    table.add_row("Academic staff contacts", str(len(staff)))
    table.add_row("Total contacts", str(len(all_contacts)))
    table.add_row("Errors", str(len(crawler.errors)))
    console.print(table)
    console.print(f"[bold green]Saved:[/] {output_path}")


if __name__ == "__main__":
    main()
