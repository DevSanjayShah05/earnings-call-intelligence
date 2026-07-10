"""
fetch_eps_surprises.py
------------------------
Pull real historical EPS estimate/actual/surprise data via ``yfinance`` for
the same company universe as ``fetch_earnings_releases.py``. This is the
"ground truth" outcome series that tone/hedge-density scores are correlated
against.

yfinance wraps Yahoo Finance's public (undocumented, free, no-key) earnings
calendar endpoint. Coverage varies by ticker and by how far back Yahoo's
calendar goes for a given name -- large caps typically have several years
of quarterly history; this is disclosed in the README rather than papered
over.

Output:
  - backend/data/processed/eps_surprises.json   committed, small

Run:
  python backend/scripts/fetch_eps_surprises.py
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any, Dict, List

import yfinance as yf

from fetch_earnings_releases import COMPANIES

PROCESSED_DIR = Path(__file__).resolve().parents[1] / "data" / "processed"


def _clean(v):
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) or math.isinf(f) else round(f, 4)


def fetch_ticker_earnings(ticker: str) -> List[Dict[str, Any]]:
    t = yf.Ticker(ticker)
    try:
        df = t.get_earnings_dates(limit=24)
    except Exception as exc:  # pragma: no cover - network resilience
        print(f"  ! {ticker}: get_earnings_dates failed: {exc}")
        return []
    if df is None or df.empty:
        return []

    records = []
    for ts, row in df.iterrows():
        eps_est = _clean(row.get("EPS Estimate"))
        eps_act = _clean(row.get("Reported EPS"))
        surprise_pct = _clean(row.get("Surprise(%)"))
        if eps_act is None:
            # Future/unreported earnings date -- nothing to correlate yet.
            continue
        records.append({
            "date": ts.strftime("%Y-%m-%d"),
            "eps_estimate": eps_est,
            "eps_actual": eps_act,
            "surprise_pct": surprise_pct,
        })
    records.sort(key=lambda r: r["date"])
    return records


def main() -> None:
    out: Dict[str, Any] = {}
    for ticker in COMPANIES:
        print(f"  - {ticker} ...")
        out[ticker] = fetch_ticker_earnings(ticker)
        time.sleep(0.5)  # be polite to Yahoo's endpoint

    dataset = {
        "source": "yfinance Ticker.get_earnings_dates() (Yahoo Finance public earnings calendar)",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "companies": out,
    }

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    out_path = PROCESSED_DIR / "eps_surprises.json"
    out_path.write_text(json.dumps(dataset, indent=2))
    covered = sum(1 for v in out.values() if v)
    print(f"\nWrote {out_path}")
    print(f"Tickers with EPS history: {covered}/{len(COMPANIES)}")


if __name__ == "__main__":
    main()
