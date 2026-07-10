"""HTML -> plain text extraction and light structuring for SEC EX-99.1
earnings press releases.

Two things this module deliberately does, both worth calling out because
they materially affect the tone/hedge metrics downstream:

1. **Boilerplate is cut.** Every EX-99.1 ends with a large, mostly-recycled
   "Forward-Looking Statements" / "Safe Harbor" legal section that is dense
   with hedging language ("may", "could", "believes", "uncertainties" ...)
   by design -- it's SEC-driven risk-disclosure boilerplate, not a signal of
   management's actual tone that quarter, and it barely changes wording
   quarter over quarter. Scoring it would flood the hedge-density metric
   with a large, roughly constant term that has nothing to do with the
   comparison this project is trying to make. We cut the text at the first
   recognized boilerplate heading and score everything before it.
2. **Executive quotes are extracted separately**, via regex over
   ``"..." said Name, Title`` / ``Name, Title, said "..."`` patterns. This
   is best-effort: press releases are not consistently formatted, so not
   every filing yields an attributed quote. When one isn't found, the
   excerpt viewer falls back to the (non-boilerplate) highlights text.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional

_TAG_RE = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL)
_BLOCK_BREAK_RE = re.compile(r"</(p|div|tr|br|li|h[1-6])\s*/?>", re.IGNORECASE)
_ANY_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"[ \t\f\v]+")
_BLANKLINES_RE = re.compile(r"\n{3,}")

_ENTITIES = {
    "&nbsp;": " ", "&amp;": "&", "&lt;": "<", "&gt;": ">",
    "&quot;": '"', "&#39;": "'", "&rsquo;": "'", "&lsquo;": "'",
    "&rdquo;": '"', "&ldquo;": '"', "&mdash;": "-", "&ndash;": "-",
}


def html_to_text(html: str) -> str:
    """Very small, dependency-free HTML -> text converter.

    Good enough for SEC's fairly plain press-release markup: strips
    script/style blocks, turns block-level closing tags into newlines,
    drops remaining tags, and unescapes common entities.
    """
    text = _TAG_RE.sub(" ", html)
    text = _BLOCK_BREAK_RE.sub("\n", text)
    text = _ANY_TAG_RE.sub(" ", text)
    for ent, ch in _ENTITIES.items():
        text = text.replace(ent, ch)
    text = re.sub(r"&#\d+;", " ", text)
    text = _WS_RE.sub(" ", text)
    lines = [ln.strip() for ln in text.split("\n")]
    text = "\n".join(ln for ln in lines if ln)
    text = _BLANKLINES_RE.sub("\n\n", text)
    return text.strip()


_BOILERPLATE_HEADINGS = [
    r"forward[\s-]looking statements",
    r"safe harbor statement",
    r"about non-gaap financial measures",
    r"use of non-gaap financial measures",
    r"non-gaap financial measures\b",
]
_BOILERPLATE_RE = re.compile("|".join(_BOILERPLATE_HEADINGS), re.IGNORECASE)


def cut_boilerplate(text: str) -> str:
    """Truncate at the first recognized boilerplate heading, if any."""
    m = _BOILERPLATE_RE.search(text)
    if m and m.start() > 400:  # guard against a false hit very early in doc
        return text[: m.start()].strip()
    return text


_TITLE_WORDS = (
    r"(?:Chief (?:Executive|Financial|Operating|Marketing|Technology) Officer"
    r"|President(?: and CEO)?|Chairman(?: and CEO)?|CEO|CFO|COO"
    r"|Chief Executive Officer|Founder(?: and CEO)?)"
)

_NAME_RE = r"[A-Z][A-Za-z.\'-]+(?:\s+[A-Z][A-Za-z.\'-]+){0,3}"

# "<quote>" said Name, Title.
_QUOTE_THEN_ATTR = re.compile(
    r'"([^"]{40,700})"\s*(?:,)?\s*(?:said|stated|commented|added|noted)\s+'
    rf"({_NAME_RE}),?\s*({_TITLE_WORDS})",
    re.IGNORECASE,
)

# Name, Title, said/commented "<quote>"
_ATTR_THEN_QUOTE = re.compile(
    rf'({_NAME_RE}),\s*({_TITLE_WORDS})[^".]{{0,40}}(?:said|stated|commented|noted)[,:]?\s*"([^"]{{40,700}})"',
    re.IGNORECASE,
)


def extract_quotes(text: str) -> List[Dict[str, str]]:
    """Best-effort extraction of attributed executive quotes.

    Returns a list of ``{"speaker", "title", "quote"}``. Not every filing
    yields a match -- press releases are not consistently formatted, and
    this project does not attempt a full grammar for it.
    """
    out: List[Dict[str, str]] = []
    seen = set()

    for m in _QUOTE_THEN_ATTR.finditer(text):
        quote, speaker, title = m.group(1).strip(), m.group(2).strip(), m.group(3).strip()
        key = quote[:80]
        if key in seen:
            continue
        seen.add(key)
        out.append({"speaker": speaker, "title": title, "quote": quote})

    for m in _ATTR_THEN_QUOTE.finditer(text):
        speaker, title, quote = m.group(1).strip(), m.group(2).strip(), m.group(3).strip()
        key = quote[:80]
        if key in seen:
            continue
        seen.add(key)
        out.append({"speaker": speaker, "title": title, "quote": quote})

    return out


def split_paragraphs(text: str, min_chars: int = 60) -> List[str]:
    """Split cleaned text into scoreable paragraphs."""
    raw = [p.strip() for p in text.split("\n") if p.strip()]
    return [p for p in raw if len(p) >= min_chars]


def find_title(html: str) -> Optional[str]:
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
    if not m:
        return None
    return html_to_text(m.group(1)).strip() or None
