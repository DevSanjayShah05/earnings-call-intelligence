import { Link } from "react-router-dom";
import type { AlertItem } from "../lib/api";
import { fmtDate, fmtNum, fmtPct } from "../lib/format";

export function AlertList({ alerts }: { alerts: AlertItem[] }) {
  if (!alerts.length) {
    return (
      <div className="empty-state">
        No company's hedge density rose materially between its two most recent filings right now.
      </div>
    );
  }
  return (
    <div className="alert-list">
      {alerts.map((a) => (
        <Link to={`/company/${a.ticker}`} className="alert-row" key={a.ticker}>
          <span className="alert-flag" />
          <div className="alert-main">
            <div className="alert-ticker">{a.ticker}</div>
            <div className="alert-desc">
              {a.name} — hedge density {fmtNum(a.hedge_density_previous)} → {fmtNum(a.hedge_density_current)}{" "}
              ({fmtDate(a.previous_filing_date)} → {fmtDate(a.filing_date)})
              {a.latest_eps_surprise_pct !== null && (
                <> · latest EPS surprise {fmtPct(a.latest_eps_surprise_pct)}</>
              )}
            </div>
          </div>
          <span className="alert-delta">+{fmtNum(a.hedge_density_delta)}</span>
        </Link>
      ))}
    </div>
  );
}
