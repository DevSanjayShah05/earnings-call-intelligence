import { Link } from "react-router-dom";
import type { CompanySummary } from "../lib/api";
import { fmtDate, fmtNum, fmtPct, fmtSigned } from "../lib/format";

const TREND_LABEL: Record<string, string> = {
  rising: "Hedging up",
  falling: "Hedging down",
  flat: "Steady",
  insufficient_data: "Limited data",
};

export function CompanyCard({ company }: { company: CompanySummary }) {
  return (
    <Link to={`/company/${company.ticker}`} className="company-card">
      <div className="company-card-head">
        <div>
          <div className="company-ticker">{company.ticker}</div>
          <div className="company-name">{company.name}</div>
        </div>
        <span className={`badge trend-${company.hedge_density_trend}`}>
          <span className="badge-dot" />
          {TREND_LABEL[company.hedge_density_trend]}
        </span>
      </div>
      <div className="company-stat-row">
        <span className="company-stat-label">Tone (latest)</span>
        <span className="company-stat-value">{fmtSigned(company.latest_tone)}</span>
      </div>
      <div className="company-stat-row">
        <span className="company-stat-label">Hedge density</span>
        <span className="company-stat-value">{fmtNum(company.latest_hedge_density)}</span>
      </div>
      <div className="company-stat-row">
        <span className="company-stat-label">Latest EPS surprise</span>
        <span className="company-stat-value">{fmtPct(company.latest_eps_surprise_pct)}</span>
      </div>
      <div className="company-stat-row">
        <span className="company-stat-label">Last filing</span>
        <span className="company-stat-value">{fmtDate(company.latest_filing_date)}</span>
      </div>
    </Link>
  );
}
