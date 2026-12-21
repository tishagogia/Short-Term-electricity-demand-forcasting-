import type { DailyStat, PeriodStat } from "@/types/grid";

export type Hourly = [string, number];

export const PERIODS = [
  { name: "Early Morning (00-06)", from: 0, to: 6 },
  { name: "Morning Ramp (06-10)", from: 6, to: 10 },
  { name: "Midday Peak (10-16)", from: 10, to: 16 },
  { name: "Evening Peak (16-20)", from: 16, to: 20 },
  { name: "Night Ramp-down (20-24)", from: 20, to: 24 },
];

export function inRange(rows: Hourly[], start: string, end: string): Hourly[] {
  return rows.filter(([t]) => {
    const d = t.slice(0, 10);
    return d >= start && d <= end;
  });
}

export function dailyStats(rows: Hourly[]): DailyStat[] {
  const m = new Map<string, { sum: number; n: number; max: number }>();
  for (const [t, v] of rows) {
    const d = t.slice(0, 10);
    const s = m.get(d) ?? { sum: 0, n: 0, max: -Infinity };
    s.sum += v;
    s.n += 1;
    s.max = Math.max(s.max, v);
    m.set(d, s);
  }
  return [...m.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([date, s]) => ({ date, avg: s.sum / s.n, peak: s.max }));
}

/** average demand for each hour of the day (0..23) */
export function hourlyProfile(rows: Hourly[]): number[] {
  const sum = Array(24).fill(0);
  const n = Array(24).fill(0);
  for (const [t, v] of rows) {
    const h = Number(t.slice(11, 13));
    sum[h] += v;
    n[h] += 1;
  }
  return sum.map((s, h) => (n[h] ? s / n[h] : 0));
}

export function periodStats(rows: Hourly[]): PeriodStat[] {
  const prof = hourlyProfile(rows);
  return PERIODS.map((p) => {
    const slice = prof.slice(p.from, p.to);
    return { period: p.name, avgLoad: slice.reduce((a, b) => a + b, 0) / slice.length };
  });
}
