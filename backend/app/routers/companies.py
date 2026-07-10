"""Company tone/hedge data, excerpt viewer, and alert endpoints."""
from __future__ import annotations

from typing import List

from fastapi import APIRouter, HTTPException

from ..models.schemas import AlertItem, CompanyDetail, CompanySummary, ExcerptsResponse
from ..services import data_loader

router = APIRouter(prefix="/api/companies", tags=["companies"])


def _summary(company: dict) -> CompanySummary:
    return CompanySummary(
        ticker=company["ticker"],
        name=company["name"],
        cik=company["cik"],
        n_periods=company["n_periods"],
        latest_filing_date=company["latest_filing_date"],
        latest_tone=company["latest_tone"],
        latest_hedge_density=company["latest_hedge_density"],
        latest_eps_surprise_pct=company["latest_eps_surprise_pct"],
        hedge_density_delta=company["hedge_density_delta"],
        hedge_density_trend=company["hedge_density_trend"],
    )


@router.get("", response_model=List[CompanySummary])
def list_all():
    return [_summary(c) for c in data_loader.list_companies()]


@router.get("/alerts", response_model=List[AlertItem])
def alerts():
    """Companies whose hedge density rose materially in their most recent
    filing vs. the one before it -- the "rising hedge density" watchlist."""
    return data_loader.rising_alerts()


@router.get("/{ticker}", response_model=CompanyDetail)
def company_detail(ticker: str):
    c = data_loader.get_company(ticker)
    if c is None:
        raise HTTPException(status_code=404, detail=f"Unknown ticker '{ticker}'")
    return CompanyDetail(**_summary(c).model_dump(), periods=c["periods"], correlation=c["correlation"])


@router.get("/{ticker}/excerpts", response_model=ExcerptsResponse)
def company_excerpts(ticker: str):
    c = data_loader.get_company(ticker)
    curated = data_loader.get_curated_for_ticker(ticker)
    if c is None and not curated:
        raise HTTPException(status_code=404, detail=f"Unknown ticker '{ticker}'")
    return data_loader.build_excerpts(ticker)
