import type { DemandPoint, ForecastPoint } from "@/types/grid";
import { fmtMW, fmtNum } from "./format";
import { hourlyProfile, inRange, type Hourly } from "./stats";

export type Level = "above" | "usual" | "below" | "na";

export interface Tile {
  ts: string;
  predicted: number;
  lower: number;
  upper: number;
  actual?: number | null;
  vsUsualPct: number | null;
  level: Level;
  isPeak: boolean;
  isLow: boolean;
}

export interface Outlook {
  now: number;
  nowTs: string;
  peak: ForecastPoint;
  low: ForecastPoint;
  ramp: { change: number; from: string; to: string };
  vsUsualPct: number | null;
  tiles: Tile[];
  headline: string;
  lines: string[];
  when: (ts: string) => string;
}

/** typical demand for each hour of the day, from the Aug-Sep 2022 period (falls back to all data) */
export function usualProfile(hourly: Hourly[]): number[] | null {
  if (!hourly.length) return null;
  const end = hourly[hourly.length - 1][0].slice(0, 10);
  const rows = inRange(hourly, "2022-08-01", end);
  const prof = hourlyProfile(rows.length > 100 ? rows : hourly);
  return prof.every((v) => v > 0) ? prof : null;
}

export function buildOutlook(
  history: DemandPoint[],
  forecast: ForecastPoint[],
  usual: number[] | null
): Outlook | null {
  if (!history.length || !forecast.length) return null;
  const nowPt = history[history.length - 1];
  const originDay = nowPt.timestamp.slice(0, 10);
  const when = (ts: string) =>
    ts.slice(11, 16) + (ts.slice(0, 10) !== originDay ? " (next day)" : "");

  const peak = forecast.reduce((a, b) => (b.predicted > a.predicted ? b : a));
  const low = forecast.reduce((a, b) => (b.predicted < a.predicted ? b : a));

  // fastest 1-hour change (4 steps), starting from "now"
  const series = [{ ts: nowPt.timestamp, v: nowPt.demand }, ...forecast.map((f) => ({ ts: f.timestamp, v: f.predicted }))];
  let ramp = { change: 0, from: series[0].ts, to: series[series.length - 1].ts };
  for (let i = 0; i + 4 < series.length; i++) {
    const c = series[i + 4].v - series[i].v;
    if (Math.abs(c) > Math.abs(ramp.change)) ramp = { change: c, from: series[i].ts, to: series[i + 4].ts };
  }

  const usualOf = (ts: string) => (usual ? usual[Number(ts.slice(11, 13))] : null);
  const pct = (f: ForecastPoint) => {
    const u = usualOf(f.timestamp);
    return u ? (f.predicted / u - 1) * 100 : null;
  };
  const pcts = forecast.map(pct).filter((p): p is number => p != null);
  const vsUsualPct = pcts.length ? pcts.reduce((a, b) => a + b, 0) / pcts.length : null;

  const tiles: Tile[] = forecast
    .filter((_, i) => (i + 1) % 4 === 0)
    .map((f) => {
      const p = pct(f);
      return {
        ts: f.timestamp,
        predicted: f.predicted,
        lower: f.lower,
        upper: f.upper,
        actual: f.actual,
        vsUsualPct: p,
        level: p == null ? "na" : p > 3 ? "above" : p < -3 ? "below" : "usual",
        isPeak: f.timestamp === peak.timestamp,
        isLow: f.timestamp === low.timestamp,
      };
    });

  const lines = [
    `Lowest point: ${fmtMW(low.predicted)} around ${when(low.timestamp)}.`,
    `At the peak, demand will most likely be between ${fmtNum(peak.lower)} and ${fmtNum(peak.upper)} MW.`,
    `Fastest change: demand ${ramp.change >= 0 ? "rises" : "falls"} by ${fmtNum(Math.abs(ramp.change))} MW in one hour (${when(ramp.from)} to ${when(ramp.to)}).`,
  ];
  if (vsUsualPct != null) {
    lines.push(
      Math.abs(vsUsualPct) < 1
        ? "Overall this is close to the usual demand for these hours."
        : `Overall this is about ${Math.abs(vsUsualPct).toFixed(1)}% ${vsUsualPct > 0 ? "above" : "below"} the usual demand for these hours.`
    );
  }

  return {
    now: nowPt.demand,
    nowTs: nowPt.timestamp,
    peak,
    low,
    ramp,
    vsUsualPct,
    tiles,
    headline: `Demand is expected to peak at ${fmtMW(peak.predicted)} around ${when(peak.timestamp)}.`,
    lines,
    when,
  };
}
