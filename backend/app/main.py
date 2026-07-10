"""
Between the Lines — Earnings Call Intelligence API.

FastAPI service serving precomputed tone (FinBERT) and hedging-language
metrics extracted from real SEC EDGAR 8-K Exhibit 99.1 earnings press
releases, correlated against real EPS surprise history from yfinance.
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routers import companies
from .services import data_loader

app = FastAPI(
    title="Between the Lines API",
    description="Earnings-communication tone & hedging-language intelligence, "
                 "built on real SEC EDGAR press releases and real EPS surprise history.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(companies.router)


@app.get("/api/health", tags=["meta"])
def health():
    ds = data_loader.load_dataset()
    return {
        "status": "ok",
        "companies": len(ds["companies"]),
        "generated_utc": ds["meta"].get("generated_utc"),
        "finbert_model": ds["meta"].get("finbert_model"),
    }


@app.get("/api/meta", tags=["meta"])
def meta():
    return data_loader.load_dataset()["meta"]
