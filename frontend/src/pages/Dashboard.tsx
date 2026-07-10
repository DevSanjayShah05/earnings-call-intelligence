import { useEffect, useState } from "react";
import { AlertList } from "../components/AlertList";
import { CompanyCard } from "../components/CompanyCard";
import { api, type AlertItem, type CompanySummary, type Meta } from "../lib/api";

export function Dashboard() {
  const [companies, setCompanies] = useState<CompanySummary[] | null>(null);
  const [alerts, setAlerts] = useState<AlertItem[] | null>(null);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.companies(), api.alerts(), api.meta()])
      .then(([c, a, m]) => {
        setCompanies(c);
        setAlerts(a);
        setMeta(m);
      })
      .catch((e) => setError(String(e)));
  }, []);

  if (error) return <div className="page"><div className="empty-state">Failed to load: {error}</div></div>;
  if (!companies || !alerts) return <div className="page"><div className="empty-state">Loading real filings…</div></div>;

  return (
    <div className="page">
      <div className="page-kicker">Exploratory NLP research tool</div>
      <h1 className="page-title">Does management's tone shift before guidance disappoints?</h1>
      <p className="page-dek">
        Each company below is scored from its real SEC EDGAR 8-K Exhibit 99.1 earnings
        press releases — FinBERT tone and a hand-built hedging-language lexicon,
        correlated against real EPS surprise history from Yahoo Finance. This is a
        small-sample exploratory read, not a trading signal.
        {meta && (
          <>
            {" "}Currently covering <strong>{meta.companies_covered}</strong> companies,
            last built {new Date(meta.generated_utc).toLocaleDateString()}.
          </>
        )}
      </p>

      <div className="card" style={{ marginBottom: 26 }}>
        <div className="card-header">
          <span className="card-title">Rising hedge density</span>
          <span className="card-note">quarter-over-quarter jump in hedging language, most recent filing vs. prior</span>
        </div>
        <AlertList alerts={alerts} />
      </div>

      <div className="card-header" style={{ padding: "0 0 12px", border: "none" }}>
        <span className="card-title">All companies</span>
      </div>
      <div className="company-grid">
        {companies.map((c) => (
          <CompanyCard company={c} key={c.ticker} />
        ))}
      </div>
    </div>
  );
}
