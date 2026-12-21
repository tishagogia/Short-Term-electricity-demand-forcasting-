"use client";

import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceArea,
  ReferenceDot,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { DemandPoint, ForecastPoint } from "@/types/grid";
import { fmtK, fmtNum } from "@/utils/format";

interface Row {
  ts: string;
  actual: number | null;
  forecast: number | null;
  band: [number, number] | null;
  lower: number | null;
  upper: number | null;
}

interface TipProps {
  active?: boolean;
  payload?: { payload: Row }[];
}

const BLUE = "#2563eb";
const ORANGE = "#ea580c";

function Tip({ active, payload }: TipProps) {
  if (!active || !payload || !payload.length) return null;
  const r = payload[0].payload;
  return (
    <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs shadow-lg">
      <p className="mb-1 font-semibold text-slate-900">{r.ts.slice(0, 10)} {r.ts.slice(11, 16)}</p>
      {r.forecast != null && (
        <p className="text-orange-600">Forecast: <b>{fmtNum(r.forecast)} MW</b></p>
      )}
      {r.lower != null && r.upper != null && (
        <p className="text-slate-500">Likely range: {fmtNum(r.lower)} to {fmtNum(r.upper)} MW</p>
      )}
      {r.actual != null && (
        <p className="text-blue-600">Actual: <b>{fmtNum(r.actual)} MW</b></p>
      )}
    </div>
  );
}

export default function ForecastChart({
  history,
  forecast,
  historyHours = 24,
  height = 340,
}: {
  history: DemandPoint[];
  forecast: ForecastPoint[];
  historyHours?: number;
  height?: number;
}) {
  const hist = history.slice(-(historyHours * 4 + 1));
  const rows: Row[] = hist.map((h) => ({
    ts: h.timestamp,
    actual: h.demand,
    forecast: null,
    band: null,
    lower: null,
    upper: null,
  }));
  if (rows.length) {
    // join forecast line and band to the last known value
    const last = rows[rows.length - 1];
    last.forecast = last.actual;
    last.band = last.actual != null ? [last.actual, last.actual] : null;
  }
  forecast.forEach((f) =>
    rows.push({
      ts: f.timestamp,
      actual: f.actual ?? null,
      forecast: f.predicted,
      band: [f.lower, f.upper],
      lower: f.lower,
      upper: f.upper,
    })
  );

  const origin = hist.length ? hist[hist.length - 1].timestamp : undefined;
  const end = forecast.length ? forecast[forecast.length - 1].timestamp : undefined;
  const peak = forecast.length ? forecast.reduce((a, b) => (b.predicted > a.predicted ? b : a)) : null;
  const hasActual = forecast.some((f) => f.actual != null);
  const hours = Math.round(forecast.length / 4);

  return (
    <div>
      <div className="mb-2 flex flex-wrap gap-x-5 gap-y-1 text-xs text-slate-600">
        <span className="flex items-center gap-1.5"><span className="h-0.5 w-5 rounded bg-blue-600" />Demand so far{hasActual ? " / what really happened" : ""}</span>
        <span className="flex items-center gap-1.5"><span className="h-0.5 w-5 border-t-2 border-dashed border-orange-600" />Forecast</span>
        <span className="flex items-center gap-1.5"><span className="h-3 w-5 rounded-sm bg-orange-500/20" />Likely range</span>
      </div>
      <div className="w-full" style={{ height }}>
        <ResponsiveContainer>
          <ComposedChart data={rows} margin={{ top: 16, right: 16, bottom: 0, left: 0 }}>
            <CartesianGrid stroke="#e2e8f0" vertical={false} />
            <XAxis
              dataKey="ts"
              tickFormatter={(t) => String(t).slice(11, 16)}
              minTickGap={36}
              tick={{ fontSize: 11, fill: "#64748b" }}
            />
            <YAxis
              tickFormatter={fmtK}
              tick={{ fontSize: 11, fill: "#64748b" }}
              width={44}
              domain={[
                (min: number) => Math.floor(min / 5000) * 5000 - 5000,
                (max: number) => Math.ceil(max / 5000) * 5000 + 5000,
              ]}
            />
            <Tooltip content={(p) => <Tip {...(p as unknown as TipProps)} />} />
            {origin && end && (
              <ReferenceArea
                x1={origin}
                x2={end}
                fill="#f97316"
                fillOpacity={0.05}
                label={{ value: `Next ${hours} h`, position: "insideTop", fontSize: 11, fill: "#c2410c" }}
              />
            )}
            <Area type="monotone" dataKey="band" stroke="none" fill={ORANGE} fillOpacity={0.18} isAnimationActive={false} connectNulls={false} />
            <Line type="monotone" dataKey="actual" stroke={BLUE} strokeWidth={2.5} dot={false} isAnimationActive={false} connectNulls={false} />
            <Line type="monotone" dataKey="forecast" stroke={ORANGE} strokeWidth={2.5} strokeDasharray="6 4" dot={false} isAnimationActive={false} connectNulls={false} />
            {origin && (
              <ReferenceLine x={origin} stroke="#475569" strokeDasharray="3 3" label={{ value: "Now", position: "top", fontSize: 11, fill: "#334155" }} />
            )}
            {peak && <ReferenceDot x={peak.timestamp} y={peak.predicted} r={5} fill={ORANGE} stroke="#fff" strokeWidth={2} />}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
