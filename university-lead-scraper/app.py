#!/usr/bin/env python3
"""
Local web UI for the Turkish University Lead Scraper.

Run this instead of the CLI for a point-and-click experience:

    python app.py

Then open http://127.0.0.1:5000 in your browser. Everything runs on your
own machine — nothing is uploaded anywhere, and the server stops the
moment you close this process (Ctrl+C).
"""
from __future__ import annotations

import threading
import time
import uuid
from pathlib import Path

from flask import Flask, request, jsonify, render_template, send_file, abort

from lib.run import run_scrape, ScrapeError, slugify

app = Flask(__name__)

JOBS_DIR = Path(__file__).resolve().parent / "jobs_output"
JOBS_DIR.mkdir(exist_ok=True)

# In-memory job registry. Fine for a single-user local tool; not meant to
# survive a server restart or serve multiple concurrent people.
_jobs: dict[str, dict] = {}
_jobs_lock = threading.Lock()

MAX_LOG_LINES = 200


def _update_job(job_id: str, **kwargs):
    with _jobs_lock:
        _jobs[job_id].update(kwargs)


def _append_log(job_id: str, line: str):
    with _jobs_lock:
        log = _jobs[job_id]["log"]
        log.append(line)
        if len(log) > MAX_LOG_LINES:
            del log[: len(log) - MAX_LOG_LINES]


def _run_job(job_id: str, params: dict):
    def log(msg):
        _append_log(job_id, str(msg))

    def on_page_done(url, status):
        with _jobs_lock:
            _jobs[job_id]["pages_visited"] += 1
            _jobs[job_id]["last_url"] = url
        log(f"[{status}] {url}")

    try:
        result = run_scrape(
            university=params["university"],
            output=str(JOBS_DIR / f"{job_id}_{slugify(params['university'])}_leads.xlsx"),
            proxy=params.get("proxy") or None,
            force=params.get("force", False),
            priority_only=params.get("priority_only", False),
            delay=params.get("delay", 2.0),
            max_pages=params.get("max_pages", 40),
            log=log,
            on_page_done=on_page_done,
        )
        _update_job(
            job_id, status="done", output_path=result.output_path,
            priority_count=result.priority_count, staff_count=result.staff_count,
            total_count=result.total_count, pages_visited=result.pages_visited,
            error_count=len(result.errors), homepage=result.homepage,
        )
    except ScrapeError as e:
        _update_job(job_id, status="error", error=str(e))
    except Exception as e:  # keep the UI informative even on unexpected failures
        log(f"Unexpected error: {e}")
        _update_job(job_id, status="error", error=f"Unexpected error: {e}")


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/scrape", methods=["POST"])
def start_scrape():
    data = request.get_json(force=True) or {}
    university = (data.get("university") or "").strip()
    if not university:
        return jsonify({"error": "University name is required."}), 400

    job_id = uuid.uuid4().hex[:12]
    with _jobs_lock:
        _jobs[job_id] = {
            "status": "running",
            "university": university,
            "log": [],
            "pages_visited": 0,
            "last_url": "",
            "started_at": time.time(),
        }

    params = {
        "university": university,
        "priority_only": bool(data.get("priority_only")),
        "force": bool(data.get("force")),
        "delay": float(data.get("delay", 2.0)),
        "max_pages": int(data.get("max_pages", 40)),
        "proxy": data.get("proxy") or None,
    }
    thread = threading.Thread(target=_run_job, args=(job_id, params), daemon=True)
    thread.start()
    return jsonify({"job_id": job_id})


@app.route("/api/status/<job_id>")
def job_status(job_id):
    with _jobs_lock:
        job = _jobs.get(job_id)
        if not job:
            return jsonify({"error": "Unknown job id"}), 404
        return jsonify({**job, "log": job["log"][-40:]})


@app.route("/api/download/<job_id>")
def download(job_id):
    with _jobs_lock:
        job = _jobs.get(job_id)
    if not job or job.get("status") != "done":
        abort(404)
    return send_file(job["output_path"], as_attachment=True)


if __name__ == "__main__":
    print("University Lead Scraper UI running at http://127.0.0.1:5000")
    app.run(host="127.0.0.1", port=5000, debug=False)
