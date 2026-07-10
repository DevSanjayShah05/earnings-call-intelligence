import type { ReactNode } from "react";
import { Link } from "react-router-dom";

export function Layout({ children }: { children: ReactNode }) {
  return (
    <div className="app-shell">
      <header className="masthead">
        <div className="masthead-inner">
          <Link to="/" className="brand">
            <span className="brand-title">Between the Lines</span>
            <span className="brand-rule" />
            <span className="brand-sub">Earnings-communication tone &amp; hedging intelligence</span>
          </Link>
          <div className="masthead-meta">
            real SEC EDGAR press releases · FinBERT + hedge lexicon ·{" "}
            <a href="https://www.sec.gov/cgi-bin/browse-edgar" target="_blank" rel="noreferrer">
              data.sec.gov
            </a>
          </div>
        </div>
      </header>
      <main>{children}</main>
    </div>
  );
}
