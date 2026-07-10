"""
build_dataset.py
------------------
Combine the real extracted EDGAR press-release text (press_releases.json)
and real yfinance EPS-surprise history (eps_surprises.json) into the single
compact dataset the FastAPI app reads at runtime.

For each press release this script:
  1. Scores tone with FinBERT (paragraph-level, then averaged) --
     ``analysis/finbert.py``.
  2. Scores hedge density with the hand-built lexicon --
     ``analysis/hedging.py``.
  3. Matches the filing to the nearest real yfinance earnings-calendar date
     within a +/-5 day window (8-K Item 2.02 filings are made same-day or
     next-day relative to the earnings announcement) to attach the real
     reported EPS and surprise percentage for that same quarter.
  4. Computes a small, explicitly-labeled exploratory correlation: does a
     quarter's hedge density / tone correlate with the *next* quarter's EPS
     surprise (a lag-1 relationship, matching the "tone shifts before
     guidance disappoints" hypothesis this project is exploring). With a
     handful of quarters per company this is NOT a statistically powered
     result -- it is reported as such everywhere it appears.

This is the only script that loads the FinBERT model; the API never does.

Output:
  - backend/data/processed/dataset.json   committed, ~1-3 MB depending on
    how many filings were extracted (real press-release text takes real
    space -- this is not "small" in the same sense as a pure-numeric
    fundamentals table, and is disclosed as such in the README).

Run (after fetch_earnings_releases.py and fetch_eps_surprises.py):
  python backend/scripts/build_dataset.py
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from analysis import finbert, hedging  # noqa: E402

PROCESSED_DIR = BACKEND_DIR / "data" / "processed"
MATCH_WINDOW_DAYS = 5


def _parse_date(s: str) -> date:
    return datetime.strptime(s, "%Y-%m-%d").date()


def _nearest_eps(filing_date: str, eps_records: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not eps_records:
        return None
    fd = _parse_date(filing_date)
    best, best_diff = None, None
    for rec in eps_records:
        diff = abs((_parse_date(rec["date"]) - fd).days)
        if diff <= MATCH_WINDOW_DAYS and (best_diff is None or diff < best_diff):
            best, best_diff = rec, diff
    if best is None:
        return None
    return {**best, "match_diff_days": best_diff}


def _pearson(xs: List[float], ys: List[float]) -> Optional[float]:
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    vx = sum((x - mx) ** 2 for x in xs)
    vy = sum((y - my) ** 2 for y in ys)
    if vx == 0 or vy == 0:
        return None
    return round(cov / ((vx ** 0.5) * (vy ** 0.5)), 4)


def score_filing(filing: Dict[str, Any]) -> Dict[str, Any]:
    paragraphs = filing.get("paragraphs") or [filing["body_text"]]
    para_scores = finbert.score_paragraphs(paragraphs)
    tone = finbert.aggregate_tone(para_scores)
    hd = hedging.hedge_density(filing["body_text"])
    avg_pos = round(sum(p["positive"] for p in para_scores) / len(para_scores), 4) if para_scores else 0.0
    avg_neg = round(sum(p["negative"] for p in para_scores) / len(para_scores), 4) if para_scores else 0.0
    avg_neu = round(sum(p["neutral"] for p in para_scores) / len(para_scores), 4) if para_scores else 0.0
    return {"tone": tone, "positive": avg_pos, "negative": avg_neg, "neutral": avg_neu, "hedge_density": hd}


def build_company(company: Dict[str, Any], eps_by_ticker: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    ticker = company["ticker"]
    eps_records = eps_by_ticker.get(ticker, [])
    filings = sorted(company["filings"], key=lambda f: f["filing_date"])

    periods = []
    for f in filings:
        scores = score_filing(f)
        eps_match = _nearest_eps(f["filing_date"], eps_records)
        periods.append({
            "accession_number": f["accession_number"],
            "filing_date": f["filing_date"],
            "report_date": f["report_date"],
            "source_url": f["source_url"],
            "document_title": f["document_title"],
            "char_count": f["char_count"],
            "body_text": f["body_text"],
            "quotes": f["quotes"],
            "tone": scores["tone"],
            "finbert_positive": scores["positive"],
            "finbert_negative": scores["negative"],
            "finbert_neutral": scores["neutral"],
            "hedge_density": scores["hedge_density"],
            "eps_estimate": eps_match["eps_estimate"] if eps_match else None,
            "eps_actual": eps_match["eps_actual"] if eps_match else None,
            "eps_surprise_pct": eps_match["surprise_pct"] if eps_match else None,
            "eps_match_date": eps_match["date"] if eps_match else None,
        })

    # Exploratory lag-1 correlation: period[i]'s tone/hedge vs period[i+1]'s
    # EPS surprise. Only defined where both values exist for the pair.
    tone_x, hedge_x, surprise_y = [], [], []
    for i in range(len(periods) - 1):
        nxt = periods[i + 1]
        if nxt["eps_surprise_pct"] is None:
            continue
        tone_x.append(periods[i]["tone"])
        hedge_x.append(periods[i]["hedge_density"])
        surprise_y.append(nxt["eps_surprise_pct"])

    correlation = {
        "n_pairs": len(surprise_y),
        "tone_vs_next_surprise_r": _pearson(tone_x, surprise_y),
        "hedge_density_vs_next_surprise_r": _pearson(hedge_x, surprise_y),
        "note": (
            "Exploratory correlation on a small per-company sample (a "
            "handful of quarters). Not a validated predictive model -- see "
            "README 'Data gaps / limitations'."
        ),
    }

    return {
        "ticker": ticker,
        "name": company["name"],
        "cik": company["cik"],
        "periods": periods,
        "correlation": correlation,
    }


def main() -> None:
    press = json.loads((PROCESSED_DIR / "press_releases.json").read_text())
    eps = json.loads((PROCESSED_DIR / "eps_surprises.json").read_text())
    eps_by_ticker = eps.get("companies", {})

    print(f"Scoring {len(press['companies'])} companies with FinBERT + hedge lexicon "
          f"(this loads the FinBERT model once; first call is the slow one) ...")

    t0 = time.time()
    companies = []
    for i, company in enumerate(press["companies"], 1):
        n_filings = len(company["filings"])
        print(f"  [{i}/{len(press['companies'])}] {company['ticker']}: scoring {n_filings} filing(s) ...")
        companies.append(build_company(company, eps_by_ticker))
    elapsed = time.time() - t0
    print(f"Scoring complete in {elapsed:.1f}s")

    dataset = {
        "source": "Tone/hedge scores computed offline from real SEC EDGAR EX-99.1 "
                   "press releases (FinBERT + hand-built hedge lexicon); EPS surprise "
                   "from yfinance's public earnings calendar.",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "finbert_model": finbert.MODEL_NAME,
        "match_window_days": MATCH_WINDOW_DAYS,
        "companies": companies,
    }

    out_path = PROCESSED_DIR / "dataset.json"
    out_path.write_text(json.dumps(dataset, indent=2))
    size_kb = out_path.stat().st_size / 1024
    print(f"\nWrote {out_path} ({size_kb:.0f} KB)")


if __name__ == "__main__":
    main()
