#!/usr/bin/env python3
"""
Turkish University Lead Scraper (CLI)
======================================
Collects B2B contact leads (deans, department heads, library directors,
rector's office, and academic staff) from a Turkish university's public
website and exports them to an Excel workbook.

Usage:
    python scraper.py "Dokuz Eylul Universitesi"
    python scraper.py "Ege Universitesi" --priority-only --delay 3

For a browser-based UI instead of the command line, run `python app.py`
and open http://127.0.0.1:5000 (see README.md).
"""
from __future__ import annotations

import argparse
import sys

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn
from rich.table import Table

from lib.run import run_scrape, ScrapeError

console = Console()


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
    verbose_log = (lambda msg: console.log(msg)) if args.verbose else (lambda msg: None)

    console.rule(f"[bold cyan]University Lead Scraper[/] — {args.university}")

    try:
        with Progress(
            SpinnerColumn(), TextColumn("[progress.description]{task.description}"),
            BarColumn(), TextColumn("{task.completed}/{task.total} pages"),
            TimeElapsedColumn(), console=console,
        ) as progress:
            task = progress.add_task("Crawling site", total=args.max_pages)

            def on_page_done(url, status):
                progress.update(task, advance=1, description=f"[cyan]Visited[/] {url[:70]}")

            result = run_scrape(
                university=args.university, output=args.output, proxy=args.proxy,
                force=args.force, priority_only=args.priority_only, delay=args.delay,
                max_pages=args.max_pages, config_path=args.config,
                log=verbose_log, on_page_done=on_page_done,
            )
    except ScrapeError as e:
        console.print(f"[bold red]{e}[/]")
        sys.exit(1)

    if result.error_log_path:
        console.print(f"[yellow]Failed URLs logged to:[/] {result.error_log_path}")

    table = Table(title="Scrape Summary")
    table.add_column("Metric")
    table.add_column("Value", justify="right")
    table.add_row("Pages visited", str(result.pages_visited))
    table.add_row("Priority contacts", str(result.priority_count))
    table.add_row("Academic staff contacts", str(result.staff_count))
    table.add_row("Total contacts", str(result.total_count))
    table.add_row("Errors", str(len(result.errors)))
    console.print(table)
    console.print(f"[bold green]Saved:[/] {result.output_path}")


if __name__ == "__main__":
    main()
