import {
  Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer,
  Tooltip, XAxis, YAxis,
} from "recharts";
import type { CompanyDetail } from "../lib/api";
import { fmtDate, fmtPct, fmtSigned, hex } from "../lib/format";

interface RowTooltipProps {
  active?: boolean;
  payload?: Array<{ payload: Record<string, unknown> }>;
  valueKey: "tone" | "surprise";
}

function RowTip({ active, payload, valueKey }: RowTooltipProps) {
  if (!active || !payload?.length) return null;
  const row = payload[0].payload as { filing_date: string; tone: number; surprise: number | null };
  return (
    <div className="rc-tip">
      <div className="t-date">{fmtDate(row.filing_date)}</div>
      {valueKey === "tone" ? (
        <div className="t-row">
          <span className="t-name">FinBERT tone</span>
          <span className="t-val">{fmtSigned(row.tone)}</span>
        </div>
      ) : (
        <div className="t-row">
          <span className="t-name">EPS surprise</span>
          <span className="t-val">{row.surprise === null ? "no match" : fmtPct(row.surprise)}</span>
        </div>
      )}
    </div>
  );
}

/** Two small-multiple diverging bar charts (each its own y-axis, sharing an
 * x-axis of filing dates) rather than one dual-axis chart -- tone (FinBERT
 * P(positive) - P(negative)) and the real EPS surprise %, so a reader can
 * visually compare the two series without the distortion a shared/second
 * axis would introduce. */
export function TonePanel({ company }: { company: CompanyDetail }) {
  const pos = hex("--pos");
  const neg = hex("--neg");
  const muted = hex("--text-muted");
  const grid = hex("--gridline");

  const data = company.periods.map((p) => ({
    filing_date: p.filing_date,
    label: fmtDate(p.filing_date).replace(",", "").slice(0, 6),
    tone: p.tone,
    surprise: p.eps_surprise_pct,
  }));

  return (
    <>
      <div className="chart-panel-body">
        <div style={{ fontSize: 11.5, color: "var(--text-secondary)", marginBottom: 4 }}>
          Management tone (FinBERT, P(positive) − P(negative) per press release)
        </div>
        <ResponsiveContainer width="100%" height={130}>
          <BarChart data={data} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
            <CartesianGrid stroke={grid} strokeDasharray="2 4" vertical={false} />
            <XAxis dataKey="label" hide />
            <YAxis
              width={38}
              stroke={muted}
              tick={{ fill: muted, fontSize: 10, fontFamily: "var(--font-mono)" }}
              tickLine={false}
              domain={["auto", "auto"]}
            />
            <ReferenceLine y={0} stroke={muted} strokeWidth={1} />
            <Tooltip content={<RowTip valueKey="tone" />} cursor={{ fill: "rgba(0,0,0,0.04)" }} />
            <Bar dataKey="tone" radius={[3, 3, 3, 3]} maxBarSize={22}>
              {data.map((d, i) => (
                <Cell key={i} fill={d.tone >= 0 ? pos : neg} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="chart-panel-body">
        <div style={{ fontSize: 11.5, color: "var(--text-secondary)", marginBottom: 4 }}>
          Real EPS surprise (yfinance earnings calendar, matched to this filing's quarter)
        </div>
        <ResponsiveContainer width="100%" height={130}>
          <BarChart data={data} margin={{ top: 4, right: 8, left: 0, bottom: 4 }}>
            <CartesianGrid stroke={grid} strokeDasharray="2 4" vertical={false} />
            <XAxis
              dataKey="label"
              stroke={muted}
              tick={{ fill: muted, fontSize: 10, fontFamily: "var(--font-mono)" }}
              tickLine={false}
            />
            <YAxis
              width={38}
              stroke={muted}
              tick={{ fill: muted, fontSize: 10, fontFamily: "var(--font-mono)" }}
              tickLine={false}
              domain={["auto", "auto"]}
              tickFormatter={(v) => `${v}%`}
            />
            <ReferenceLine y={0} stroke={muted} strokeWidth={1} />
            <Tooltip content={<RowTip valueKey="surprise" />} cursor={{ fill: "rgba(0,0,0,0.04)" }} />
            <Bar dataKey="surprise" radius={[3, 3, 3, 3]} maxBarSize={22}>
              {data.map((d, i) => (
                <Cell key={i} fill={(d.surprise ?? 0) >= 0 ? pos : neg} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="legend-row">
        <span className="legend-item">
          <span className="legend-swatch" style={{ background: pos }} /> Positive
        </span>
        <span className="legend-item">
          <span className="legend-swatch" style={{ background: neg }} /> Negative
        </span>
      </div>
    </>
  );
}
