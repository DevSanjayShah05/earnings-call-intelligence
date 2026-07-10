"""Pydantic schemas for API responses."""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel


class PeriodTone(BaseModel):
    accession_number: str
    filing_date: str
    report_date: Optional[str] = None
    source_url: str
    document_title: Optional[str] = None
    char_count: int
    tone: float
    finbert_positive: float
    finbert_negative: float
    finbert_neutral: float
    hedge_density: float
    eps_estimate: Optional[float] = None
    eps_actual: Optional[float] = None
    eps_surprise_pct: Optional[float] = None
    eps_match_date: Optional[str] = None


class CorrelationSummary(BaseModel):
    n_pairs: int
    tone_vs_next_surprise_r: Optional[float] = None
    hedge_density_vs_next_surprise_r: Optional[float] = None
    note: str


class CompanySummary(BaseModel):
    ticker: str
    name: str
    cik: int
    n_periods: int
    latest_filing_date: Optional[str] = None
    latest_tone: Optional[float] = None
    latest_hedge_density: Optional[float] = None
    latest_eps_surprise_pct: Optional[float] = None
    hedge_density_delta: Optional[float] = None
    hedge_density_trend: str  # "rising" | "falling" | "flat" | "insufficient_data"


class CompanyDetail(CompanySummary):
    periods: List[PeriodTone]
    correlation: CorrelationSummary


class Quote(BaseModel):
    speaker: str
    title: str
    quote: str


class HedgeMatchSpan(BaseModel):
    phrase: str
    category: str
    start: int
    end: int


class AnnotatedText(BaseModel):
    text: str
    matches: List[HedgeMatchSpan]
    hedge_count: int
    word_count: int
    hedge_density: float


class ExcerptDocument(BaseModel):
    source_type: str  # "edgar_live" | "curated_sample"
    ticker: str
    filing_date: Optional[str] = None
    source_url: Optional[str] = None
    source_label: Optional[str] = None
    document_title: Optional[str] = None
    tone: Optional[float] = None
    hedge_density: Optional[float] = None
    quotes: List[Quote] = []
    annotated: AnnotatedText


class ExcerptsResponse(BaseModel):
    ticker: str
    live_count: int
    curated_count: int
    excerpts: List[ExcerptDocument]


class AlertItem(BaseModel):
    ticker: str
    name: str
    filing_date: str
    previous_filing_date: str
    hedge_density_current: float
    hedge_density_previous: float
    hedge_density_delta: float
    latest_eps_surprise_pct: Optional[float] = None
