"""
fetch_earnings_releases.py
---------------------------
Pull real, free, live earnings-release text directly from SEC EDGAR: for a
basket of large-cap public companies, find recent 8-K filings that report
Item 2.02 ("Results of Operations and Financial Condition") -- the standard
form for announcing quarterly results -- locate the Exhibit 99.1 press
release attached to each, and extract its text.

These press releases routinely include company-authored "highlights"
narrative and, often, a quoted paragraph of CEO/CFO commentary. That is
real, live, free text (no API key, no scraping ban risk if you respect the
User-Agent + rate-limit contract) -- this is the project's primary data
source. It is NOT a full earnings-call transcript (SEC doesn't publish
those; transcript services like AlphaSense/Motley Fool license or scrape
audio-derived transcripts, which is exactly the accessibility gap this
project is about) -- see the README for what that limitation means for the
"tone" analysis.

Outputs:
  - backend/data/cache/**                      raw SEC JSON + HTML (gitignored)
  - backend/data/processed/press_releases.json  extracted text, committed --
    this is the real source text the app's /excerpts endpoint serves and
    that build_dataset.py scores with FinBERT + the hedge lexicon.

Run:
  python backend/scripts/fetch_earnings_releases.py
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from bs4 import BeautifulSoup

import sec_client
from text_extract import cut_boilerplate, extract_quotes, find_title, html_to_text, split_paragraphs

PROCESSED_DIR = sec_client.BASE_DIR / "data" / "processed"

# Company universe. Deliberately modest (large, well-covered names) so the
# live EDGAR pipeline has a good chance of finding a real EX-99.1 exhibit
# with genuine narrative/quote text for each -- not every issuer formats
# its 8-K the same way, and some (a minority) don't get included below if
# no usable exhibit is found. See the README for the final, actual list.
COMPANIES: Dict[str, str] = {
    "AAPL": "Apple Inc.",
    "MSFT": "Microsoft Corporation",
    "AMZN": "Amazon.com, Inc.",
    "GOOGL": "Alphabet Inc.",
    "META": "Meta Platforms, Inc.",
    "NVDA": "NVIDIA Corporation",
    "TSLA": "Tesla, Inc.",
    "JPM": "JPMorgan Chase & Co.",
    "WMT": "Walmart Inc.",
    "DIS": "The Walt Disney Company",
    "NFLX": "Netflix, Inc.",
    "INTC": "Intel Corporation",
    "KO": "The Coca-Cola Company",
    "PEP": "PepsiCo, Inc.",
    "SBUX": "Starbucks Corporation",
}

FILINGS_PER_COMPANY = 6  # most recent 8-Ks with Item 2.02, per company
MIN_BODY_CHARS = 500  # skip a filing if the extracted body is implausibly short


def _iter_recent_8ks(cik: int) -> List[Dict[str, Any]]:
    subs = sec_client.fetch_submissions(cik)
    recent = subs.get("filings", {}).get("recent", {})
    forms = recent.get("form", [])
    items = recent.get("items", [])
    accessions = recent.get("accessionNumber", [])
    filing_dates = recent.get("filingDate", [])
    report_dates = recent.get("reportDate", [])
    primary_docs = recent.get("primaryDocument", [])

    out = []
    for i in range(len(forms)):
        if forms[i] != "8-K":
            continue
        if "2.02" not in (items[i] if i < len(items) else ""):
            continue
        out.append({
            "accessionNumber": accessions[i],
            "filingDate": filing_dates[i],
            "reportDate": report_dates[i] if i < len(report_dates) else None,
            "primaryDocument": primary_docs[i] if i < len(primary_docs) else None,
        })
    out.sort(key=lambda f: f["filingDate"], reverse=True)
    return out


def _find_ex99_filename(cik: int, accession: str, accession_nodash: str) -> Optional[str]:
    """Find the Exhibit 99.1 (or 99, or 99.2-as-fallback) document filename
    using SEC's own "Type" column on the filing's index page -- authoritative,
    unlike guessing from filenames (issuers name exhibit files inconsistently)."""
    html = sec_client.fetch_filing_index_page(cik, accession, accession_nodash)
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table", class_="tableFile")
    if table is None:
        return None

    exact_991, any_ex99 = [], []
    for row in table.find_all("tr"):
        cells = row.find_all("td")
        if len(cells) < 4:
            continue
        doc_type = cells[3].get_text(strip=True).upper()
        link = row.find("a")
        if not link or not link.get("href"):
            continue
        filename = link["href"].rsplit("/", 1)[-1]
        # iXBRL viewer links look like "/ix?doc=/Archives/.../file.htm"; the
        # real filename is the query-string tail.
        if "doc=" in filename:
            filename = filename.split("doc=")[-1].rsplit("/", 1)[-1]
        if doc_type in ("EX-99.1", "EX-99"):
            exact_991.append(filename)
        elif doc_type.startswith("EX-99"):
            any_ex99.append(filename)

    if exact_991:
        return exact_991[0]
    if any_ex99:
        return any_ex99[0]
    return None


def fetch_company(ticker: str, name: str, cik: int) -> Dict[str, Any]:
    print(f"  - {ticker} (CIK {cik}) {name} ...")
    filings = _iter_recent_8ks(cik)[:FILINGS_PER_COMPANY]
    records = []
    for f in filings:
        accession_nodash = f["accessionNumber"].replace("-", "")
        try:
            filename = _find_ex99_filename(cik, f["accessionNumber"], accession_nodash)
        except Exception as exc:  # pragma: no cover - network resilience
            print(f"      ! index fetch failed for {f['accessionNumber']}: {exc}")
            continue
        if not filename:
            print(f"      - {f['accessionNumber']} ({f['filingDate']}): no EX-99.1 found, skipping")
            continue
        try:
            html = sec_client.fetch_document_text(cik, accession_nodash, filename)
        except Exception as exc:  # pragma: no cover
            print(f"      ! doc fetch failed for {filename}: {exc}")
            continue
        if not html:
            continue

        title = find_title(html)
        text = html_to_text(html)
        body = cut_boilerplate(text)
        if len(body) < MIN_BODY_CHARS:
            print(f"      - {f['accessionNumber']}: body too short ({len(body)} chars), skipping")
            continue

        quotes = extract_quotes(body)
        paragraphs = split_paragraphs(body)

        records.append({
            "accession_number": f["accessionNumber"],
            "filing_date": f["filingDate"],
            "report_date": f["reportDate"],
            "source_url": f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession_nodash}/{filename}",
            "document_title": title,
            "body_text": body,
            "paragraphs": paragraphs,
            "quotes": quotes,
            "char_count": len(body),
        })
        print(f"      + {f['accessionNumber']} ({f['filingDate']}): {len(body)} chars, "
              f"{len(paragraphs)} paragraphs, {len(quotes)} attributed quote(s)")

    return {
        "ticker": ticker,
        "name": name,
        "cik": cik,
        "filings": records,
    }


def main() -> None:
    print("Loading ticker -> CIK map from SEC ...")
    cik_map = sec_client.load_ticker_cik_map()

    companies: List[Dict[str, Any]] = []
    for ticker, name in COMPANIES.items():
        cik = cik_map.get(ticker.upper())
        if cik is None:
            print(f"  ! {ticker}: not found in SEC ticker map, skipping")
            continue
        record = fetch_company(ticker, name, cik)
        if record["filings"]:
            companies.append(record)
        else:
            print(f"  ! {ticker}: no usable EX-99.1 filings found, dropping from dataset")

    dataset = {
        "source": "SEC EDGAR 8-K Item 2.02 filings, Exhibit 99.1 earnings press releases (data.sec.gov)",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "user_agent": sec_client.USER_AGENT,
        "note": (
            "Text is the real EX-99.1 press-release body as filed, with the "
            "recurring Forward-Looking-Statements/Safe-Harbor boilerplate "
            "section cut (see text_extract.py). This is NOT an earnings-call "
            "transcript -- SEC does not publish those; see README."
        ),
        "companies": companies,
    }

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    out_path = PROCESSED_DIR / "press_releases.json"
    out_path.write_text(json.dumps(dataset, indent=2))
    size_kb = out_path.stat().st_size / 1024
    print(f"\nWrote {out_path} ({size_kb:.0f} KB)")

    total_filings = sum(len(c["filings"]) for c in companies)
    print(f"Companies with usable data: {len(companies)}/{len(COMPANIES)}")
    print(f"Total press releases extracted: {total_filings}")


if __name__ == "__main__":
    main()
