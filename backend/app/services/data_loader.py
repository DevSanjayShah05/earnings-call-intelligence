"""Load the precomputed tone/hedge dataset and the curated excerpt sample.

Tone (FinBERT) and hedge-density scores are computed offline by
``scripts/build_dataset.py`` -- the app never runs FinBERT or hits SEC/Yahoo
live. Hedge-phrase *highlighting* (span detection for the excerpt viewer) is
cheap regex matching, so it is applied on read rather than precomputed, to
avoid duplicating span offsets for the same text twice in the committed
dataset.
"""
from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

BASE_DIR = Path(__file__).resolve().parents[2]  # backend/
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from analysis import hedging  # noqa: E402

DATASET_PATH = BASE_DIR / "data" / "processed" / "dataset.json"
CURATED_PATH = BASE_DIR / "data" / "curated" / "excerpts.json"

# Hedge-density delta (matched phrases per 100 words, quarter over quarter)
# above which we flag a company as "rising" in the alert list / trend badge.
RISING_THRESHOLD = 0.15


def _trend(delta: Optional[float]) -> str:
    if delta is None:
        return "insufficient_data"
    if delta > RISING_THRESHOLD:
        return "rising"
    if delta < -RISING_THRESHOLD:
        return "falling"
    return "flat"


@lru_cache(maxsize=1)
def load_dataset() -> Dict[str, Any]:
    raw = json.loads(DATASET_PATH.read_text())
    companies: Dict[str, Dict[str, Any]] = {}
    for comp in raw["companies"]:
        periods = comp["periods"]
        latest = periods[-1] if periods else None
        prev = periods[-2] if len(periods) >= 2 else None
        delta = round(latest["hedge_density"] - prev["hedge_density"], 4) if (latest and prev) else None
        companies[comp["ticker"]] = {
            **comp,
            "n_periods": len(periods),
            "latest_filing_date": latest["filing_date"] if latest else None,
            "latest_tone": latest["tone"] if latest else None,
            "latest_hedge_density": latest["hedge_density"] if latest else None,
            "latest_eps_surprise_pct": latest["eps_surprise_pct"] if latest else None,
            "hedge_density_delta": delta,
            "hedge_density_trend": _trend(delta),
        }
    return {
        "meta": {
            "source": raw.get("source"),
            "generated_utc": raw.get("generated_utc"),
            "finbert_model": raw.get("finbert_model"),
            "match_window_days": raw.get("match_window_days"),
            "companies_covered": len(companies),
        },
        "companies": companies,
    }


@lru_cache(maxsize=1)
def load_curated() -> Dict[str, Any]:
    if not CURATED_PATH.exists():
        return {"source": None, "excerpts": []}
    return json.loads(CURATED_PATH.read_text())


def list_companies() -> List[Dict[str, Any]]:
    return list(load_dataset()["companies"].values())


def get_company(ticker: str) -> Optional[Dict[str, Any]]:
    return load_dataset()["companies"].get(ticker.upper())


def get_curated_for_ticker(ticker: str) -> List[Dict[str, Any]]:
    return [e for e in load_curated().get("excerpts", []) if e["ticker"].upper() == ticker.upper()]


def rising_alerts() -> List[Dict[str, Any]]:
    """Companies whose most recent filing's hedge density jumped materially
    over the prior one -- the "rising hedge density" watchlist."""
    alerts: List[Dict[str, Any]] = []
    for comp in list_companies():
        periods = comp["periods"]
        if len(periods) < 2:
            continue
        latest, prev = periods[-1], periods[-2]
        delta = round(latest["hedge_density"] - prev["hedge_density"], 4)
        if delta > RISING_THRESHOLD:
            alerts.append({
                "ticker": comp["ticker"],
                "name": comp["name"],
                "filing_date": latest["filing_date"],
                "previous_filing_date": prev["filing_date"],
                "hedge_density_current": latest["hedge_density"],
                "hedge_density_previous": prev["hedge_density"],
                "hedge_density_delta": delta,
                "latest_eps_surprise_pct": latest["eps_surprise_pct"],
            })
    alerts.sort(key=lambda a: a["hedge_density_delta"], reverse=True)
    return alerts


def build_excerpts(ticker: str) -> Dict[str, Any]:
    """Merge live-EDGAR excerpts with the curated sample for one ticker,
    both annotated with hedge-phrase highlight spans for the viewer."""
    company = get_company(ticker)
    excerpts: List[Dict[str, Any]] = []

    if company:
        for period in company["periods"]:
            excerpts.append({
                "source_type": "edgar_live",
                "ticker": ticker.upper(),
                "filing_date": period["filing_date"],
                "source_url": period["source_url"],
                "source_label": "SEC EDGAR 8-K Exhibit 99.1 (live pipeline)",
                "document_title": period["document_title"],
                "tone": period["tone"],
                "hedge_density": period["hedge_density"],
                "quotes": period["quotes"],
                "annotated": hedging.annotate(period["body_text"]),
            })

    for item in get_curated_for_ticker(ticker):
        excerpts.append({
            "source_type": "curated_sample",
            "ticker": ticker.upper(),
            "filing_date": item.get("date"),
            "source_url": item.get("attribution_url"),
            "source_label": f"Curated sample — {item.get('attribution_outlet')}",
            "document_title": item.get("context"),
            "tone": None,
            "hedge_density": None,
            "quotes": [{"speaker": item["speaker"], "title": item["title"], "quote": item["quote"]}],
            "annotated": hedging.annotate(item["quote"]),
        })

    excerpts.sort(key=lambda e: e.get("filing_date") or "", reverse=True)
    live_count = sum(1 for e in excerpts if e["source_type"] == "edgar_live")
    curated_count = len(excerpts) - live_count
    return {
        "ticker": ticker.upper(),
        "live_count": live_count,
        "curated_count": curated_count,
        "excerpts": excerpts,
    }
