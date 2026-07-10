"""Hedging-language lexicon and hedge-density scoring.

Complements FinBERT's dense tone score with an interpretable, hand-built
lexicon of hedging / qualifying language that analysts and journalists have
long used as an informal heuristic for guidance risk -- a sudden jump in
"headwinds", "cautious", "subject to" language quarter-over-quarter is the
kind of thing an experienced earnings-call listener notices before it shows
up in the numbers. This module is a transparent, non-ML complement to
FinBERT: every matched phrase is inspectable and traceable back to the
source text, which a dense sentiment score alone is not.

Hedge density is reported as matched phrases per 100 words, so it is
comparable across documents of very different length (a two-paragraph
highlights section vs. a five-page press release).

This lexicon is a reasonable, hand-curated starting point, not a validated
NLP artifact -- see the README's "Data gaps / limitations" section.
"""
from __future__ import annotations

import re
from typing import Dict, List, TypedDict

# Grouped by rhetorical function. The grouping doesn't change how a phrase is
# scored (every match counts equally toward density) -- it exists purely to
# make the lexicon auditable and easy to extend.
HEDGE_LEXICON: Dict[str, List[str]] = {
    "modal_uncertainty": [
        "may", "might", "could", "would", "should", "believe", "believes",
        "believed", "expect", "expects", "expected", "anticipate",
        "anticipates", "anticipated", "intend", "intends", "intended",
        "estimate", "estimates", "estimated", "plan to", "plans to",
        "seek to", "seeks to", "aim to", "hope to",
    ],
    "risk_qualifiers": [
        "uncertain", "uncertainty", "uncertainties", "volatile", "volatility",
        "challenging", "challenges", "challenge", "headwind", "headwinds",
        "cautious", "caution", "cautiously", "risk factors",
        "no assurance", "cannot guarantee", "cannot predict",
        "difficult to predict", "hard to predict",
    ],
    "conditional_scope": [
        "subject to", "depends on", "depend on", "dependent upon",
        "dependent on", "in light of", "to the extent", "if and when",
        "may vary", "could vary", "as a result of", "assuming",
        "contingent on", "contingent upon", "absent any", "barring",
    ],
    "soft_outlook": [
        "we hope", "cautiously optimistic", "remain optimistic",
        "mixed results", "softening", "soft demand", "pressure on",
        "under pressure", "remains to be seen", "monitoring closely",
        "continue to evaluate", "continue to monitor", "reassess",
        "de-prioritize", "moderating",
    ],
}

# Flatten to (phrase, category) tuples sorted longest-first so multi-word
# phrases are matched (and reserved) before their single-word substrings.
_ALL_PHRASES: List[tuple] = sorted(
    ((phrase, cat) for cat, phrases in HEDGE_LEXICON.items() for phrase in phrases),
    key=lambda pc: -len(pc[0]),
)

def _pattern_for(phrase: str) -> re.Pattern:
    body = r"\b" + re.escape(phrase).replace(r"\ ", r"\s+") + r"\b"
    if phrase == "may":
        # SEC press releases open with a dateline and a dividend-payment
        # paragraph full of "May 1, 2026"-style dates; the calendar month
        # would otherwise be miscounted as the modal hedge word "may" on
        # essentially every filing. Exclude "May <digit>" (date) while still
        # catching the modal use ("results may vary").
        body += r"(?!\s+\d)"
    return re.compile(body, re.IGNORECASE)


_PATTERNS = [(phrase, cat, _pattern_for(phrase)) for phrase, cat in _ALL_PHRASES]

_WORD_RE = re.compile(r"[A-Za-z']+")


class HedgeMatch(TypedDict):
    phrase: str
    category: str
    start: int
    end: int


def find_hedge_matches(text: str) -> List[HedgeMatch]:
    """Find non-overlapping hedge-phrase matches in ``text``.

    Longer phrases are reserved first (e.g. "subject to" wins over a bare
    "to") by scanning the lexicon longest-phrase-first and marking matched
    character ranges as taken.
    """
    if not text:
        return []
    taken = bytearray(len(text))
    matches: List[HedgeMatch] = []
    for _phrase, cat, pattern in _PATTERNS:
        for m in pattern.finditer(text):
            s, e = m.start(), m.end()
            if any(taken[s:e]):
                continue
            for i in range(s, e):
                taken[i] = 1
            matches.append({"phrase": m.group(0), "category": cat, "start": s, "end": e})
    matches.sort(key=lambda mm: mm["start"])
    return matches


def hedge_density(text: str) -> float:
    """Hedge-phrase occurrences per 100 words."""
    words = _WORD_RE.findall(text or "")
    if not words:
        return 0.0
    matches = find_hedge_matches(text)
    return round(len(matches) / len(words) * 100, 3)


def annotate(text: str) -> Dict:
    """Full annotation payload for the excerpt viewer: text + hedge spans."""
    matches = find_hedge_matches(text)
    words = _WORD_RE.findall(text or "")
    density = round(len(matches) / len(words) * 100, 3) if words else 0.0
    return {
        "text": text,
        "matches": matches,
        "hedge_count": len(matches),
        "word_count": len(words),
        "hedge_density": density,
    }
