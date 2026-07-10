"""Shared SEC EDGAR HTTP client helpers.

SEC requires a descriptive ``User-Agent`` header on every request; omitting
it (or sending a generic one) gets you an HTTP 403. See ``USER_AGENT`` below
-- swap in a real contact if you fork this.

Endpoints used across this project's fetch scripts:
  - Ticker -> CIK map:      https://www.sec.gov/files/company_tickers.json
  - Submissions (filing list): https://data.sec.gov/submissions/CIK{cik10}.json
  - Filing directory listing:  https://www.sec.gov/Archives/edgar/data/{cik}/{accession_nodash}/index.json
  - Individual documents:      https://www.sec.gov/Archives/edgar/data/{cik}/{accession_nodash}/{filename}
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, Optional

import requests

USER_AGENT = "BetweenTheLines research-project contact@example.com"
HEADERS = {"User-Agent": USER_AGENT, "Accept-Encoding": "gzip, deflate"}

BASE_DIR = Path(__file__).resolve().parents[1]  # backend/
CACHE_DIR = BASE_DIR / "data" / "cache"
REQUEST_PAUSE = 0.3  # be polite to SEC (well under their 10 req/s guidance)


def _get(url: str, **kwargs) -> requests.Response:
    resp = requests.get(url, headers=HEADERS, timeout=60, **kwargs)
    resp.raise_for_status()
    time.sleep(REQUEST_PAUSE)
    return resp


def _cached_json(cache_path: Path, url: str) -> Dict[str, Any]:
    if cache_path.exists():
        return json.loads(cache_path.read_text())
    data = _get(url).json()
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(data))
    return data


def load_ticker_cik_map() -> Dict[str, int]:
    cache_path = CACHE_DIR / "company_tickers.json"
    data = _cached_json(cache_path, "https://www.sec.gov/files/company_tickers.json")
    out: Dict[str, int] = {}
    for row in data.values():
        out[row["ticker"].upper()] = int(row["cik_str"])
    return out


def fetch_submissions(cik: int) -> Dict[str, Any]:
    cik10 = str(cik).zfill(10)
    cache_path = CACHE_DIR / "submissions" / f"CIK{cik10}.json"
    return _cached_json(cache_path, f"https://data.sec.gov/submissions/CIK{cik10}.json")


def fetch_filing_index_page(cik: int, accession: str, accession_nodash: str) -> str:
    """Fetch the human-readable filing index page (the "-index.htm" page),
    which -- unlike index.json's raw directory listing -- includes SEC's own
    "Type" column (e.g. "EX-99.1") per document. This is the authoritative
    way to find the earnings-release exhibit: filenames alone are not
    consistent enough across issuers (e.g. NVIDIA names its exhibits
    ``q4fy25pr.htm`` / ``q4fy25cfocommentary.htm`` with no "99" in sight).
    """
    cik_int = int(cik)
    cache_path = CACHE_DIR / "filing_index_html" / f"{cik_int}_{accession_nodash}.htm"
    if cache_path.exists():
        return cache_path.read_text(errors="ignore")
    url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{accession_nodash}/{accession}-index.htm"
    resp = _get(url)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(resp.text)
    return resp.text


def fetch_document_text(cik: int, accession_nodash: str, filename: str) -> Optional[str]:
    """Fetch a single filing document and cache the raw HTML/text."""
    cik_int = int(cik)
    cache_path = CACHE_DIR / "documents" / f"{cik_int}_{accession_nodash}_{filename}"
    if cache_path.exists():
        return cache_path.read_text(errors="ignore")
    url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{accession_nodash}/{filename}"
    try:
        resp = _get(url)
    except requests.HTTPError:
        return None
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(resp.text)
    return resp.text
