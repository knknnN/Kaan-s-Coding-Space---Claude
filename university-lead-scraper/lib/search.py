"""Resolves a university name to its official homepage URL."""
from __future__ import annotations

import re
from urllib.parse import urlparse, parse_qs, unquote

import httpx

from .fetcher import default_headers

# Common Turkish state/foundation universities with well-known domains.
# Used as a fast path / fallback when search-engine resolution is blocked.
KNOWN_DOMAINS = {
    "dokuz eylül üniversitesi": "https://www.deu.edu.tr",
    "dokuz eylul universitesi": "https://www.deu.edu.tr",
    "ege üniversitesi": "https://www.ege.edu.tr",
    "istanbul üniversitesi": "https://www.istanbul.edu.tr",
    "boğaziçi üniversitesi": "https://www.boun.edu.tr",
    "orta doğu teknik üniversitesi": "https://www.metu.edu.tr",
    "odtü": "https://www.metu.edu.tr",
    "ankara üniversitesi": "https://www.ankara.edu.tr",
    "hacettepe üniversitesi": "https://www.hacettepe.edu.tr",
    "gazi üniversitesi": "https://www.gazi.edu.tr",
    "yıldız teknik üniversitesi": "https://www.yildiz.edu.tr",
    "koç üniversitesi": "https://www.ku.edu.tr",
    "sabancı üniversitesi": "https://www.sabanciuniv.edu",
    "bilkent üniversitesi": "https://www.bilkent.edu.tr",
}


def find_official_site(university_name: str, log=print) -> str | None:
    key = university_name.strip().lower()
    if key in KNOWN_DOMAINS:
        return KNOWN_DOMAINS[key]

    # Fall back to a DuckDuckGo HTML search (no API key required) and pick
    # the first result whose domain ends in .edu.tr (or .edu for foreign
    # campuses), which reliably identifies the official site over news
    # articles or Wikipedia.
    query = f"{university_name} resmi web sitesi"
    url = "https://duckduckgo.com/html/"
    try:
        with httpx.Client(follow_redirects=True, timeout=15.0) as client:
            resp = client.get(url, params={"q": query}, headers=default_headers())
            resp.raise_for_status()
    except Exception as e:
        log(f"[search] DuckDuckGo query failed: {e}")
        return None

    links = re.findall(r'href="(//duckduckgo\.com/l/\?uddg=[^"]+|https?://[^"]+)"', resp.text)
    candidates = []
    for href in links:
        if "uddg=" in href:
            qs = parse_qs(urlparse(href).query)
            target = qs.get("uddg", [None])[0]
            if target:
                href = unquote(target)
        candidates.append(href)

    for href in candidates:
        domain = urlparse(href).netloc.lower()
        if domain.endswith(".edu.tr") or domain.endswith(".edu"):
            if "duckduckgo" in domain:
                continue
            return f"{urlparse(href).scheme}://{urlparse(href).netloc}"

    log("[search] No .edu.tr domain found in search results.")
    return None
