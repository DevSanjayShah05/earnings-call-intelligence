import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ExcerptViewer } from "../components/ExcerptViewer";
import { HedgeDensityChart } from "../components/HedgeDensityChart";
import { TonePanel } from "../components/TonePanel";
import { api, type CompanyDetail as CompanyDetailT, type ExcerptsResponse } from "../lib/api";
import { fmtDate, fmtNum, fmtPct, fmtSigned } from "../lib/format";

export function CompanyDetail() {
  const { ticker = "" } = useParams();
  const [company, setCompany] = useState<CompanyDetailT | null>(null);
  const [excerpts, setExcerpts] = useState<ExcerptsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setCompany(null);
    setExcerpts(null);
    Promise.all([api.company(ticker), api.excerpts(ticker)])
      .then(([c, e]) => {
        setCompany(c);
        setExcerpts(e);
      })
      .catch((e) => setError(String(e)));
  }, [ticker]);

  if (error) return <div className="page"><div className="empty-state">Failed to load {ticker}: {error}</div></div>;
  if (!company || !excerpts) return <div className="page"><div className="empty-state">Loading {ticker}…</div></div>;

  const { correlation } = company;

  return (
    <div className="page">
      <Link to="/" className="back-link">← All companies</Link>
      <div className="page-kicker">{company.cik ? `CIK ${company.cik}` : ""}</div>
      <h1 className="page-title">
        {company.name} <span style={{ fontStyle: "italic", color: "var(--text-secondary)" }}>{company.ticker}</span>
      </h1>
      <p className="page-dek">
        {company.n_periods} real earnings press releases analyzed from SEC EDGAR,{" "}
        {fmtDate(company.periods[0]?.filing_date)} through {fmtDate(company.latest_filing_date)}.
      </p>

      <div className="kpi-row">
        <div className="kpi-tile">
          <div className="kpi-label">Latest tone</div>
          <div className={`kpi-value ${(company.latest_tone ?? 0) >= 0 ? "pos" : "neg"}`}>
            {fmtSigned(company.latest_tone)}
          </div>
          <div className="kpi-sub">FinBERT P(pos) − P(neg)</div>
        </div>
        <div className="kpi-tile">
          <div className="kpi-label">Hedge density</div>
          <div className="kpi-value">{fmtNum(company.latest_hedge_density)}</div>
          <div className="kpi-sub">matches / 100 words</div>
        </div>
        <div className="kpi-tile">
          <div className="kpi-label">Latest EPS surprise</div>
          <div className={`kpi-value ${(company.latest_eps_surprise_pct ?? 0) >= 0 ? "pos" : "neg"}`}>
            {fmtPct(company.latest_eps_surprise_pct)}
          </div>
          <div className="kpi-sub">yfinance earnings calendar</div>
        </div>
        <div className="kpi-tile">
          <div className="kpi-label">Trend</div>
          <div className="kpi-value" style={{ fontSize: 15, textTransform: "capitalize" }}>
            {company.hedge_density_trend.replace("_", " ")}
          </div>
          <div className="kpi-sub">vs. prior filing</div>
        </div>
      </div>

      <div className="card" style={{ marginBottom: 20 }}>
        <div className="card-header">
          <span className="card-title">Tone vs. real EPS surprise, over time</span>
          <span className="card-note">two independent y-axes, shared time axis — not overlaid</span>
        </div>
        <TonePanel company={company} />
        {correlation.n_pairs >= 3 ? (
          <div className="correlation-note">
            Exploratory lag-1 correlation (this quarter's tone/hedge density vs.{" "}
            <em>next</em> quarter's EPS surprise, n={correlation.n_pairs}): tone r ={" "}
            <span className="r-value">{correlation.tone_vs_next_surprise_r ?? "—"}</span>, hedge density r ={" "}
            <span className="r-value">{correlation.hedge_density_vs_next_surprise_r ?? "—"}</span>.{" "}
            {correlation.note}
          </div>
        ) : (
          <div className="correlation-note">
            Not enough consecutive filings yet ({correlation.n_pairs} pair
            {correlation.n_pairs === 1 ? "" : "s"}) to compute even an exploratory correlation for {company.ticker}.
          </div>
        )}
      </div>

      <div className="card" style={{ marginBottom: 20 }}>
        <div className="card-header">
          <span className="card-title">Hedge-density trend</span>
          <span className="card-note">hand-built lexicon, matches per 100 words of press-release body text</span>
        </div>
        <HedgeDensityChart company={company} />
      </div>

      <div className="card-header" style={{ padding: "0 0 12px", border: "none" }}>
        <span className="card-title">Excerpts</span>
        <span className="card-note">
          {excerpts.live_count} live EDGAR document{excerpts.live_count === 1 ? "" : "s"}
          {excerpts.curated_count > 0 && <> · {excerpts.curated_count} curated sample quote{excerpts.curated_count === 1 ? "" : "s"}</>}
          {" "}— hedge phrases <mark style={{ background: "var(--highlight)", color: "var(--highlight-ink)", padding: "0 2px", borderRadius: 2 }}>highlighted</mark>
        </span>
      </div>
      <ExcerptViewer excerpts={excerpts.excerpts} />
    </div>
  );
}
