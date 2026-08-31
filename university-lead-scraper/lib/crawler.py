"""BFS crawler that discovers and scores relevant pages on a university site."""
from __future__ import annotations

from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup

from .config import Config
from .fetcher import Fetcher
from .parser import ContactParser
from .models import Contact


def _score_link(text: str, href: str, config: Config) -> int:
    hay = f"{text} {href}".lower()
    for bad in config.skip_keywords:
        if bad in hay:
            return -1
    score = 0
    for kw in config.keywords_high:
        if kw in hay:
            score += 3
    for kw in config.keywords_medium:
        if kw in hay:
            score += 1
    return score


class Crawler:
    def __init__(self, fetcher: Fetcher, config: Config, university: str,
                 max_pages: int = 40, priority_only: bool = False, logger=None):
        self.fetcher = fetcher
        self.config = config
        self.university = university
        self.max_pages = max_pages
        self.priority_only = priority_only
        self.parser = ContactParser(config)
        self.logger = logger
        self.visited: set[str] = set()
        self.errors: list[tuple[str, str]] = []

    def _log(self, msg: str):
        if self.logger:
            self.logger(msg)

    def _same_domain(self, base: str, link: str) -> bool:
        return urlparse(base).netloc == urlparse(link).netloc

    def crawl(self, homepage: str, on_page_done=None) -> list[Contact]:
        domain = urlparse(homepage).netloc
        # (score, url) frontier, seeded with the homepage itself.
        frontier: list[tuple[int, str]] = [(10, homepage)]
        all_contacts: list[Contact] = []

        while frontier and len(self.visited) < self.max_pages:
            frontier.sort(key=lambda x: -x[0])
            score, url = frontier.pop(0)
            if url in self.visited:
                continue
            self.visited.add(url)

            html, status = self.fetcher.fetch(url)
            if on_page_done:
                on_page_done(url, status)
            if not html:
                if status not in (-1,):
                    self.errors.append((url, f"status={status}"))
                continue

            contacts = self.parser.parse(html, url, self.university)
            all_contacts.extend(contacts)

            if self.priority_only and score < 3 and url != homepage:
                # Still parsed the page (cheap), but don't expand further
                # from low-scoring pages when only priority contacts matter.
                continue

            try:
                soup = BeautifulSoup(html, "lxml")
            except Exception:
                continue

            for a in soup.find_all("a", href=True):
                href = a["href"].strip()
                if href.startswith(("#", "mailto:", "tel:", "javascript:")):
                    continue
                full_url = urljoin(url, href)
                full_url = full_url.split("#")[0]
                if not self._same_domain(homepage, full_url):
                    continue
                if full_url in self.visited:
                    continue
                link_score = _score_link(a.get_text(" ", strip=True), href, self.config)
                if link_score < 0:
                    continue
                if self.priority_only and link_score < 3:
                    continue
                if link_score > 0 or full_url == homepage:
                    frontier.append((link_score, full_url))

        return all_contacts
