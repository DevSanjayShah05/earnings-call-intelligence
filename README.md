# Between the Lines

**Earnings-communication tone & hedging-language intelligence** — quantifies
management tone and hedging language in real earnings press releases over
time, per company, and lines it up against real subsequent EPS surprises.

> One of a series of portfolio projects targeting Financial Analyst / FP&A
> and equity-research roles. This one is styled as a reading-focused NLP
> research tool (serif headline type, warm paper surface, highlighter-style
> annotation) rather than a numeric terminal — the point of the product is
> close reading of real corporate text, not a dense grid of ratios.

---

## 1. Problem framing

Institutional desks pay for tools like AlphaSense specifically to read
*between the lines* of management commentary — a subtle rise in hedging
language ("headwinds," "cautious," "subject to") often shows up before
guidance disappoints, but nobody reads every transcript closely enough to
notice, and retail investors have no equivalent tool. This project asks a
narrow, testable question with real data: **does a quarter's tone/hedging
language, measured from the company's own earnings press release, line up
with the following quarter's real EPS surprise?**

It does not claim to answer that question definitively — see [§6](#6-data-gaps--limitations-read-this-part),
which is the most important section in this README.

## 2. Data sources & methodology

This project uses **three real, free, no-API-key data sources**, combined
by three offline scripts. The FastAPI app never calls any of them live —
it only serves the resulting committed JSON.

### 2a. Primary source: SEC EDGAR 8-K Exhibit 99.1 press releases (live pipeline)

`backend/scripts/fetch_earnings_releases.py` pulls, for each company:

1. Its filing history from `https://data.sec.gov/submissions/CIK{cik10}.json`,
   filtered to **8-K filings reporting Item 2.02** ("Results of Operations
   and Financial Condition") — the standard form for announcing quarterly
   results.
2. The **Exhibit 99.1** document attached to each filing, located via SEC's
   own document-type table on the filing's index page (`-index.htm`) —
   not by guessing from filenames, which turned out to be necessary:
   issuers name their exhibit files inconsistently (NVIDIA ships
   `q4fy25pr.htm`, Meta ships `meta-12312024xexhibit991.htm`, Tesla ships
   `exhibit991.htm`). Filename-pattern matching alone silently dropped 9 of
   15 companies in an early version of this script; parsing SEC's own
   "Type" column fixed all of them.
3. The document's HTML, converted to plain text with a small dependency-free
   parser (`backend/scripts/text_extract.py`), with the recurring
   **"Forward-Looking Statements" / "Safe Harbor" boilerplate section cut**
   before scoring — that section is SEC-driven legal disclosure language,
   dense with hedge words by design and barely changes wording quarter to
   quarter, so leaving it in would flood the hedge-density metric with a
   large, roughly constant term unrelated to that quarter's actual tone.

SEC requires a descriptive `User-Agent` header on every request (omit it and
you get a 403); this project sends
`BetweenTheLines research-project contact@example.com` — swap in a real
contact if you fork this.

**This is not an earnings-call transcript.** SEC does not publish call
transcripts; that gap is exactly what makes transcript access an expensive,
institutional-tools problem in the first place. An EX-99.1 press release is
company-authored narrative (highlights, guidance, occasionally a quoted
executive paragraph) filed the same day as the call — real, free, live text,
but a different (and shorter) document than a full call transcript. See
§6.

### 2b. Real EPS surprise history: yfinance

`backend/scripts/fetch_eps_surprises.py` pulls each ticker's real
estimate/actual/surprise-% history via `yfinance`'s
`Ticker.get_earnings_dates()`, which wraps Yahoo Finance's public earnings
calendar. Each press release is matched to the nearest real earnings-calendar
date within a **5-day window** (8-K Item 2.02 filings are made same-day or
next-day relative to the announcement).

### 2c. Curated sample: real, attributed quotes (clearly separate from the live pipeline)

`backend/data/curated/excerpts.json` — **14 real, publicly reported quotes
across 12 companies**, hand-picked because they contain hedging language,
sourced from published full-call transcripts (The Motley Fool's freely
accessible `fool.com` transcript service) and news coverage (CNBC). Every
entry carries the real speaker name, exact title, and a source URL you can
follow to verify it. **This is a small demo sample, not the live pipeline**
— it exists because EX-99.1 press releases are highlights-and-numbers heavy
and rarely include a full quoted paragraph (see §6), so this gives the
excerpt viewer richer example text. Nothing in this file is invented; the
API and frontend both label every excerpt `edgar_live` or `curated_sample`
so the two are never presented as the same thing.

### 2d. Scoring: FinBERT + a hand-built hedge lexicon

`backend/scripts/build_dataset.py` runs, once, offline:

- **Tone**: [`ProsusAI/finbert`](https://huggingface.co/ProsusAI/finbert)
  (BERT-base, further pre-trained on financial text, fine-tuned 3-way
  sentiment) scores each paragraph; `tone = P(positive) − P(negative)`,
  averaged across a document's paragraphs. FinBERT is chosen over a
  general-purpose model because financial language inverts generic-English
  polarity in ways a lexicon like VADER gets wrong ("aggressive cost
  cutting" reads differently in a press release than in everyday text).
- **Hedge density**: a hand-built lexicon (`backend/analysis/hedging.py`) —
  ~70 words/phrases across four groups (modal uncertainty, risk qualifiers,
  conditional scope, soft outlook) — counted as matches per 100 words of
  body text. Every match is inspectable down to its character offsets,
  which is how the excerpt viewer highlights them.
- **Correlation**: for each company, Pearson r between quarter *N*'s
  tone/hedge density and quarter *N+1*'s real EPS surprise — reported with
  `n_pairs` on every response and explicitly labeled exploratory (see §6).

Run order: `fetch_earnings_releases.py` → `fetch_eps_surprises.py` →
`build_dataset.py`.

## 3. What actually made it in

**15 companies**, chosen as large, well-covered names likely to have both a
real EX-99.1 exhibit and yfinance earnings-calendar coverage: AAPL, MSFT,
AMZN, GOOGL, META, NVDA, TSLA, JPM, WMT, DIS, NFLX, INTC, KO, PEP, SBUX.
**All 15 yielded usable data** — 87 real press releases total (Jan 2025–Jul
2026, ~6 quarters each; JPM and WMT have 4–5 due to a shorter EDGAR filing
history window and one request timeout, respectively). This is a modest
universe by design, not an inflated one — see the task brief this project
was built against: 10–15 companies with *genuinely available* real text.

## 4. Architecture

```
earnings-call-intelligence/
├── backend/                       FastAPI app
│   ├── app/
│   │   ├── main.py                 app factory, CORS, /api/health, /api/meta
│   │   ├── routers/companies.py    list / detail / excerpts / alerts endpoints
│   │   ├── services/data_loader.py loads dataset.json, computes trend/alerts
│   │   └── models/schemas.py       Pydantic response models
│   ├── analysis/
│   │   ├── finbert.py               FinBERT tone scoring (offline use only)
│   │   └── hedging.py               hedge lexicon, density, span highlighting
│   ├── scripts/
│   │   ├── sec_client.py            shared SEC EDGAR HTTP client
│   │   ├── text_extract.py          HTML→text, boilerplate cut, quote regex
│   │   ├── fetch_earnings_releases.py
│   │   ├── fetch_eps_surprises.py
│   │   └── build_dataset.py         FinBERT + hedging + EPS match → dataset.json
│   ├── data/
│   │   ├── cache/                   raw SEC/Yahoo responses (gitignored)
│   │   ├── processed/               committed: press_releases.json, eps_surprises.json, dataset.json
│   │   └── curated/excerpts.json    committed: curated real-quote sample
│   └── requirements.txt
└── frontend/                      Vite + React 19 + TypeScript + Recharts
    └── src/
        ├── components/             TonePanel, HedgeDensityChart, ExcerptViewer, AlertList, CompanyCard
        ├── pages/                  Dashboard, CompanyDetail
        └── lib/                    api.ts (typed client), format.ts
```

**Backend → frontend contract:** all scoring happens offline in
`build_dataset.py`; the API is a thin, fast read layer over precomputed
JSON (the one exception is hedge-phrase *highlighting*, which is cheap regex
applied on read so span offsets aren't duplicated in the committed file).

### API endpoints

| Endpoint | Returns |
|---|---|
| `GET /api/companies` | Summary list — latest tone, hedge density, EPS surprise, trend badge |
| `GET /api/companies/{ticker}` | Full period-by-period tone/hedge/EPS series + exploratory correlation |
| `GET /api/companies/{ticker}/excerpts` | Live EDGAR + curated text, hedge phrases annotated with spans |
| `GET /api/companies/alerts` | "Rising hedge density" watchlist (quarter-over-quarter jump) |
| `GET /api/health`, `GET /api/meta` | Liveness + dataset provenance |

## 5. Setup & run

### Backend (FastAPI)

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt        # torch/transformers install takes a few minutes

# Refresh the committed dataset from live sources (optional — already committed):
cd scripts
python fetch_earnings_releases.py       # real SEC EDGAR press releases
python fetch_eps_surprises.py           # real yfinance EPS history
python build_dataset.py                 # FinBERT + hedge lexicon scoring (~2 min CPU)
cd ..

uvicorn app.main:app --reload --port 8003
```

API docs: `http://localhost:8003/docs`. Health check: `GET /api/health`.

### Frontend (Vite + React + TypeScript)

```bash
cd frontend
npm install
cp .env.example .env      # VITE_API_BASE=http://localhost:8003
npm run dev -- --port 5176
```

Production build: `npm run build` (outputs to `frontend/dist/`, verified to
complete with zero TypeScript/build errors).

## 6. Data gaps / limitations — read this part

This is the most important section of this README, and every point below
was true of the actual committed dataset at build time, not a hypothetical:

- **Not a call transcript.** EX-99.1 press releases are shorter and more
  numbers-forward than a full earnings call — several companies' releases
  (Apple, JPMorgan, Walmart, Disney, PepsiCo) are almost entirely tables and
  bullet highlights with little discursive prose. **Apple's hedge density
  came out at 0.0 for every one of its 6 filings** — not a bug; its EX-99.1
  genuinely contains almost no qualifying language, just results and a
  dividend notice. That's a real, if unglamorous, finding about the document
  type, not a modeling failure.
- **Zero attributed executive quotes were extracted from the live EDGAR
  pipeline** (`quotes` is `[]` for all 87 filings). The regex-based
  `"..." said Name, Title` extractor in `text_extract.py` is best-effort and
  found no reliable matches in this batch of press releases — most either
  don't include a quoted paragraph at all, or format it in a way the regex
  doesn't catch. Every attributed quote in the app comes from the **curated
  sample** (§2c), and the UI always labels which is which.
- **The hedge lexicon is a reasonable hand-built starting point, not a
  validated NLP artifact.** It has known false-positive risk (an earlier
  build miscounted "May 14, 2026" dividend dates as the modal word "may" on
  nearly every filing — fixed with a lookahead in `hedging.py`, but this is
  the kind of thing a hand lexicon over real text keeps surfacing, and
  there may be others not yet caught).
- **The correlation is genuinely exploratory.** Each company has 4–6
  quarters, so a lag-1 correlation has `n_pairs` of 2–5 — nowhere near
  enough for statistical power. The API and UI report the coefficient
  alongside `n_pairs` and a standing disclaimer every time; treat any single
  company's r as a discussion prompt, not a signal. No claim of predictive
  validity is made anywhere in this project.
- **EPS surprise % can be extreme when the estimate base is near zero** —
  Intel's dataset includes a >2000% "surprise" in one quarter purely because
  the consensus EPS estimate that quarter was a few cents; this is a known
  property of surprise-percentage math, not a data error, and is left
  unfiltered rather than silently capped.
- **Company universe is 15, not "all liquid large caps."** A handful of
  other well-covered names (Netflix's shareholder-letter format, for
  instance) were considered and worked, but names outside this list simply
  haven't been run through the pipeline — nothing about the method is
  ticker-specific, the universe is just modest by design.
- **yfinance's earnings calendar is an unofficial, undocumented public
  endpoint** — coverage and field completeness aren't contractually
  guaranteed the way an official investor-relations feed would be.

## 7. License / disclaimer

Built for portfolio demonstration purposes. Not investment advice. Real
press-release text is sourced from SEC EDGAR; real EPS data from Yahoo
Finance via `yfinance`; curated quotes carry their own real source
attribution (§2c). Tone and hedge scores are model output, not fact —
verify against the underlying filing (linked from every excerpt) before
drawing any conclusion from them.
