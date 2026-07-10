"""FinBERT-based financial tone scoring.

Uses ``ProsusAI/finbert`` -- a BERT-base model further pre-trained on
financial-domain text (10-Ks, analyst reports, earnings call transcripts)
and fine-tuned for 3-way sentiment classification -- to score short
paragraphs of earnings-release commentary. FinBERT is chosen over a
general-purpose sentiment model (e.g. VADER) specifically because financial
language is domain-inverted in ways generic lexicons get wrong: "aggressive
cost cutting" or "beat expectations" read differently in a 10-K than in
everyday English.

This module runs CPU-only. Given the modest data volume in this project
(a few dozen press releases, split into a handful of paragraphs each),
that is fast enough that a GPU is not worth the added complexity.

Scoring is done once, offline, by ``scripts/build_dataset.py`` -- the
FastAPI app never loads the model or scores text at request time; it only
serves the precomputed JSON. This mirrors the sibling projects' pattern of
"heavy computation happens in a script, the API is a thin read layer."
"""
from __future__ import annotations

from functools import lru_cache
from typing import Dict, List

MODEL_NAME = "ProsusAI/finbert"

# FinBERT's tokenizer truncates at 512 tokens; clipping characters up front
# keeps tokenization fast and avoids surprising mid-sentence truncation deep
# inside very long paragraphs.
MAX_CHARS = 1500


@lru_cache(maxsize=1)
def _pipeline():
    from transformers import AutoModelForSequenceClassification, AutoTokenizer, pipeline

    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    model = AutoModelForSequenceClassification.from_pretrained(MODEL_NAME)
    return pipeline(
        "text-classification",
        model=model,
        tokenizer=tokenizer,
        top_k=None,
        truncation=True,
        max_length=512,
    )


def score_text(text: str) -> Dict[str, float]:
    """Return ``{positive, negative, neutral, tone}`` for one chunk of text.

    ``tone`` is ``P(positive) - P(negative)``, bounded in ``[-1, 1]`` -- a
    single scalar convenient for time-series plotting and correlation,
    analogous in spirit to a compound sentiment score but produced by a
    finance-tuned transformer rather than a general lexicon.
    """
    if not text or not text.strip():
        return {"positive": 0.0, "negative": 0.0, "neutral": 1.0, "tone": 0.0}
    clipped = text.strip()[:MAX_CHARS]
    scores = _pipeline()(clipped)[0]
    by_label = {s["label"].lower(): float(s["score"]) for s in scores}
    tone = by_label.get("positive", 0.0) - by_label.get("negative", 0.0)
    return {
        "positive": round(by_label.get("positive", 0.0), 4),
        "negative": round(by_label.get("negative", 0.0), 4),
        "neutral": round(by_label.get("neutral", 0.0), 4),
        "tone": round(tone, 4),
    }


def score_paragraphs(paragraphs: List[str]) -> List[Dict[str, float]]:
    return [score_text(p) for p in paragraphs]


def aggregate_tone(paragraph_scores: List[Dict[str, float]]) -> float:
    """Mean tone across paragraphs; ``0.0`` if none were scored."""
    if not paragraph_scores:
        return 0.0
    return round(sum(p["tone"] for p in paragraph_scores) / len(paragraph_scores), 4)
