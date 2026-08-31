"""HTTP fetching layer: httpx for static pages, Playwright fallback for JS-heavy
ones, with UA rotation, retry/backoff, robots.txt checks and rate limiting."""
from __future__ import annotations

import random
import time
import urllib.robotparser as robotparser
from urllib.parse import urlparse

import httpx

try:
    from fake_useragent import UserAgent
    _ua = UserAgent()
except Exception:
    _ua = None

# Fallback list used if fake_useragent's remote UA list can't be fetched
# (e.g. offline/sandboxed environments).
FALLBACK_USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 "
    "Firefox/125.0",
]


def random_user_agent() -> str:
    if _ua is not None:
        try:
            return _ua.random
        except Exception:
            pass
    return random.choice(FALLBACK_USER_AGENTS)


def default_headers() -> dict:
    return {
        "User-Agent": random_user_agent(),
        "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
    }


class RobotsCache:
    """Caches robots.txt parsers per domain."""

    def __init__(self, force: bool = False):
        self.force = force
        self._cache: dict[str, robotparser.RobotFileParser] = {}

    def allowed(self, url: str, user_agent: str = "*") -> bool:
        if self.force:
            return True
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        rp = self._cache.get(origin)
        if rp is None:
            rp = robotparser.RobotFileParser()
            rp.set_url(f"{origin}/robots.txt")
            try:
                rp.read()
            except Exception:
                # If robots.txt is unreachable, default to allowing (best effort).
                rp = None
            self._cache[origin] = rp
        if rp is None:
            return True
        try:
            return rp.can_fetch(user_agent, url)
        except Exception:
            return True


class Fetcher:
    """Fetches pages, auto-choosing httpx (fast) or Playwright (JS-rendered).

    A page is retried via Playwright when the static fetch yields
    suspiciously little visible content, which typically means the page is a
    JS single-page-app shell.
    """

    JS_SHELL_TEXT_THRESHOLD = 400  # chars of visible text below this -> assume JS-rendered

    def __init__(self, delay: float = 2.0, force: bool = False, proxy: str | None = None,
                 max_retries: int = 3, logger=None):
        self.delay = delay
        self.robots = RobotsCache(force=force)
        self.proxy = proxy
        self.max_retries = max_retries
        self.logger = logger
        self._client = httpx.Client(
            follow_redirects=True,
            timeout=20.0,
            proxy=proxy,
            http2=True,
        )
        self._playwright = None
        self._browser = None
        self._context = None

    def _log(self, msg: str):
        if self.logger:
            self.logger(msg)

    def close(self):
        self._client.close()
        if self._context:
            self._context.close()
        if self._browser:
            self._browser.close()
        if self._playwright:
            self._playwright.stop()

    def _sleep(self):
        time.sleep(random.uniform(self.delay * 0.6, self.delay * 1.4))

    def _ensure_browser(self):
        if self._browser is not None:
            return
        from playwright.sync_api import sync_playwright
        try:
            self._playwright = sync_playwright().start()
            launch_args = {}
            if self.proxy:
                launch_args["proxy"] = {"server": self.proxy}
            self._browser = self._playwright.chromium.launch(headless=True, **launch_args)
            self._context = self._browser.new_context(
                user_agent=random_user_agent(),
                locale="tr-TR",
                extra_http_headers={"Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8"},
            )
        except Exception:
            # Leave no half-initialized state behind, otherwise the next
            # call thinks a stale/broken driver process is still usable.
            if self._playwright is not None:
                try:
                    self._playwright.stop()
                except Exception:
                    pass
            self._playwright = None
            self._browser = None
            self._context = None
            raise

    def _fetch_playwright(self, url: str) -> tuple[str, int]:
        self._ensure_browser()
        page = self._context.new_page()
        try:
            resp = page.goto(url, wait_until="networkidle", timeout=25000)
            status = resp.status if resp else 0
            html = page.content()
            return html, status
        finally:
            page.close()

    def fetch(self, url: str, user_agent_hint: str = "*", force_js: bool = False) -> tuple[str | None, int]:
        """Returns (html, status_code). html is None if blocked/failed."""
        if not self.robots.allowed(url, user_agent_hint):
            self._log(f"[robots.txt] blocked, skipping: {url}")
            return None, -1

        attempt = 0
        backoff = 1.5
        while attempt < self.max_retries:
            attempt += 1
            try:
                if force_js:
                    html, status = self._fetch_playwright(url)
                else:
                    headers = default_headers()
                    resp = self._client.get(url, headers=headers)
                    status = resp.status_code
                    html = resp.text

                    if status == 429 or status == 503:
                        wait = backoff ** attempt + random.uniform(0, 1)
                        self._log(f"[{status}] backing off {wait:.1f}s: {url}")
                        time.sleep(wait)
                        continue

                    visible_len = len(_strip_tags_len(html))
                    if visible_len < self.JS_SHELL_TEXT_THRESHOLD:
                        self._log(f"[js-detect] thin static content, retrying with Playwright: {url}")
                        try:
                            js_html, js_status = self._fetch_playwright(url)
                            html, status = js_html, js_status
                        except Exception as e:
                            # Playwright unavailable/failed: keep the static
                            # HTML we already have rather than losing the page.
                            self._log(f"[js-detect] Playwright fallback failed, using static HTML: {e}")

                self._sleep()
                return html, status
            except Exception as e:
                self._log(f"[error] attempt {attempt}/{self.max_retries} failed for {url}: {e}")
                time.sleep(backoff ** attempt)
        return None, 0


def _strip_tags_len(html: str) -> str:
    """Cheap visible-text length estimate without a full parse (perf)."""
    import re
    text = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>", " ", html)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()
