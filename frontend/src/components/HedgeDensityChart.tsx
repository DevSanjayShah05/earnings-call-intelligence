import {
  CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import type { CompanyDetail } from "../lib/api";
import { fmtDate, fmtNum, hex } from "../lib/format";

function HedgeTip({ active, payload }: { active?: boolean; payload?: Array<{ payload: Record<string, unknown> }> }) {
  if (!active || !payload?.length) return null;
  const row = payload[0].payload as { filing_date: string; hedge_density: number };
  return (
    <div className="rc-tip">
      <div className="t-date">{fmtDate(row.filing_date)}</div>
      <div className="t-row">
        <span className="t-name">Hedge density</span>
        <span className="t-val">{fmtNum(row.hedge_density)} / 100 words</span>
      </div>
    </div>
  );
}

/** Single-series magnitude trend -> one sequential hue, no legend needed
 * (the card title names the series). */
export function HedgeDensityChart({ company }: { company: CompanyDetail }) {
  const seq = hex("--seq-500");
  const muted = hex("--text-muted");
  const grid = hex("--gridline");

  const data = company.periods.map((p) => ({
    filing_date: p.filing_date,
    label: fmtDate(p.filing_date).replace(",", "").slice(0, 6),
    hedge_density: p.hedge_density,
  }));

  return (
    <div className="chart-panel-body">
      <ResponsiveContainer width="100%" height={190}>
        <LineChart data={data} margin={{ top: 6, right: 10, left: 0, bottom: 4 }}>
          <CartesianGrid stroke={grid} strokeDasharray="2 4" vertical={false} />
          <XAxis
            dataKey="label"
            stroke={muted}
            tick={{ fill: muted, fontSize: 10.5, fontFamily: "var(--font-mono)" }}
            tickLine={false}
          />
          <YAxis
            width={38}
            stroke={muted}
            tick={{ fill: muted, fontSize: 10.5, fontFamily: "var(--font-mono)" }}
            tickLine={false}
          />
          <Tooltip content={<HedgeTip />} cursor={{ stroke: muted, strokeDasharray: "3 3" }} />
          <Line
            type="monotone"
            dataKey="hedge_density"
            stroke={seq}
            strokeWidth={2}
            dot={{ r: 4, fill: seq }}
            activeDot={{ r: 6 }}
            connectNulls
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
