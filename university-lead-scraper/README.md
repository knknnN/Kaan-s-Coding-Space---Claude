# Turkish University Lead Scraper

CLI tool that collects B2B contact leads (rector's office, deans, department
heads, library directors, and academic staff) from a Turkish university's
public website and exports them to Excel.

## Setup

```bash
cd university-lead-scraper
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
playwright install chromium   # one-time, needed for JS-rendered pages
```

## Usage — web UI (recommended)

```bash
python app.py
```

Then open **http://127.0.0.1:5000** in your browser. Type a university
name, tweak options if you want, click **Start Scrape**, and watch progress
live. When it finishes, click **Download Excel** to get the `.xlsx`.

Everything runs on your own machine — the server exists only for as long
as `python app.py` is running (stop it any time with `Ctrl+C`), and no data
leaves your computer except the requests it makes to the university site
you point it at. Job results are also saved to `jobs_output/` on disk.

## Usage — CLI

```bash
python scraper.py "Dokuz Eylül Üniversitesi"
python scraper.py "Ege Üniversitesi" --priority-only --delay 3
python scraper.py "Some Foundation Uni" --output leads.xlsx --verbose
```

### Options

| Flag | Description |
|---|---|
| `--output filename.xlsx` | Custom output filename |
| `--proxy http://...` | Route requests through a proxy |
| `--force` | Bypass robots.txt (off by default — the tool respects it) |
| `--priority-only` | Only crawl pages likely to hold priority contacts (faster) |
| `--delay 2` | Base delay in seconds between requests (randomized ±40%) |
| `--max-pages 40` | Cap on pages crawled per university |
| `--config path.yaml` | Use a different keyword config file |
| `--verbose` | Show per-page fetch/parse logs |

## How it works

1. `lib/search.py` resolves the university name to its official `.edu.tr`
   homepage (a small known-domain list, then a DuckDuckGo HTML search
   fallback).
2. `lib/fetcher.py` fetches each page with `httpx` first; if the visible
   text is suspiciously short (a sign of a JS-rendered shell), it retries
   the same page with Playwright. Requests get rotated User-Agents,
   Turkish `Accept-Language` headers, jittered delays, robots.txt checks,
   and exponential backoff on 429/503.
3. `lib/crawler.py` does a scored BFS crawl from the homepage, following
   only same-domain links whose text/URL matches the Turkish/English
   keywords in `config.yaml` (contact, faculty, staff, library, etc.) and
   skipping obvious noise (news, events, student clubs).
4. `lib/parser.py` extracts names, academic titles (Prof. Dr., Doç. Dr.,
   Dr. Öğr. Üyesi, ...), emails, and phone numbers from each page, and
   tags priority roles (Rektör, Dekan, Bölüm Başkanı, Kütüphane Müdürü)
   using `config.yaml`'s `priority_roles` map.
5. `lib/exporter.py` writes the results to a 3-sheet `.xlsx` workbook:
   **Priority Contacts**, **Academic Staff**, and **Summary**.

Failed URLs (after 3 retries) are logged to `<output>.errors.log`.

## Customizing keywords per university

Edit `config.yaml` → `university_overrides` and key it by the exact name
you pass on the command line, e.g.:

```yaml
university_overrides:
  "Some University":
    extra_keywords: ["personel dizini"]
```

## A note on data handling

This tool only collects information universities already publish on public
staff/contact pages. Since it gathers personal data (names, work emails,
phone numbers) at scale, keep your outreach and storage of the results
compliant with Turkey's KVKK (and GDPR, if you contact anyone in the EU) —
e.g. use the data for legitimate B2B contact purposes, honor opt-outs, and
don't retain it longer than needed.

## Known limitation of this build environment

This project was developed and unit-tested against a local mock site in a
sandboxed dev environment whose outbound network is restricted to a small
allowlist (package registries etc.) — it could not reach real `.edu.tr`
domains or download the Playwright browser binary from there. All scraping,
parsing, crawling, robots.txt, dedup, and Excel-export logic was verified
end-to-end against the mock site (see the fixes below). Run it from your
own machine, where `playwright install chromium` and real network access
both work, for the live Dokuz Eylül Üniversitesi run.
