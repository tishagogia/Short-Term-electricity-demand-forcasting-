"use client";

import { useEffect, useMemo, useState } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import AppLayout from "@/components/layout/AppLayout";
import ChartCard from "@/components/common/ChartCard";
import DemoBanner from "@/components/common/DemoBanner";
import KpiCard from "@/components/common/KpiCard";
import PageHeader from "@/components/common/PageHeader";
import { getHistory } from "@/services/gridApi";
import type { DataSource, HistoryData } from "@/types/grid";
import { downloadCsv, fmtK, fmtMW, fmtNum, fmtTime } from "@/utils/format";
import { dailyStats, inRange } from "@/utils/stats";

const addDays = (d: string, n: number) => {
  const t = new Date(d + "T00:00:00Z");
  t.setUTCDate(t.getUTCDate() + n);
  return t.toISOString().slice(0, 10);
};

export default function HistoricalPage() {
  const [history, setHistory] = useState<HistoryData | null>(null);
  const [source, setSource] = useState<DataSource>("mock");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [range, setRange] = useState<[string, string] | null>(null);

  function apply(a: string, b: string) {
    setStart(a);
    setEnd(b);
    setRange([a, b]);
  }

  useEffect(() => {
    getHistory().then((r) => {
      setHistory(r.data);
      setSource(r.source);
      const last = r.data.hourly[r.data.hourly.length - 1][0].slice(0, 10);
      apply(addDays(last, -29), last);
    });
  }, []);

  const rows = useMemo(
    () => (history && range ? inRange(history.hourly, range[0], range[1]) : []),
    [history, range]
  );
  const daily = useMemo(() => dailyStats(rows), [rows]);

  if (!history || !range) return <AppLayout><p className="text-slate-500">Loading...</p></AppLayout>;

  const minDate = history.hourly[0][0].slice(0, 10);
  const maxDate = history.hourly[history.hourly.length - 1][0].slice(0, 10);
  const latest = [...rows].reverse().slice(0, 50);
  const hi = rows.length ? rows.reduce((a, b) => (b[1] > a[1] ? b : a)) : null;
  const lo = rows.length ? rows.reduce((a, b) => (b[1] < a[1] ? b : a)) : null;
  const avg = rows.length ? rows.reduce((s, r) => s + r[1], 0) / rows.length : null;

  const chips: { label: string; a: string; b: string }[] = [
    { label: "Last 7 days", a: addDays(maxDate, -6), b: maxDate },
    { label: "Last 30 days", a: addDays(maxDate, -29), b: maxDate },
    { label: "Aug-Sep (test period)", a: "2022-08-01", b: maxDate },
    { label: "All data", a: minDate, b: maxDate },
  ];

  return (
    <AppLayout>
      <PageHeader title="Historical Demand" subtitle="Look back at past all-India demand" />
      <DemoBanner source={source} message={`Real data: cleaned NLDC all-India demand, hourly average (${minDate} to ${maxDate}).`} />

      <div className="space-y-5">
        <ChartCard title="Choose a period">
          <div className="flex flex-wrap items-end gap-3">
            {chips.map((c) => {
              const on = range[0] === c.a && range[1] === c.b;
              return (
                <button
                  key={c.label}
                  onClick={() => apply(c.a < minDate ? minDate : c.a, c.b)}
                  className={`rounded-full border px-3.5 py-1.5 text-sm font-medium ${
                    on ? "border-blue-600 bg-blue-600 text-white" : "border-slate-300 bg-white text-slate-600 hover:bg-slate-50"
                  }`}
                >
                  {c.label}
                </button>
              );
            })}
          </div>
          <div className="mt-4 flex flex-wrap items-end gap-3">
            <label className="text-xs font-semibold uppercase text-slate-500">
              From
              <input type="date" value={start} min={minDate} max={maxDate} onChange={(e) => setStart(e.target.value)} className="mt-1 block rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm font-normal text-slate-900" />
            </label>
            <label className="text-xs font-semibold uppercase text-slate-500">
              To
              <input type="date" value={end} min={minDate} max={maxDate} onChange={(e) => setEnd(e.target.value)} className="mt-1 block rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm font-normal text-slate-900" />
            </label>
            <button
              onClick={() => start && end && start <= end && setRange([start, end])}
              className="rounded-md bg-blue-600 px-4 py-1.5 text-sm font-semibold text-white hover:bg-blue-700"
            >
              Show
            </button>
          </div>
        </ChartCard>

        <div className="grid gap-4 sm:grid-cols-3">
          <KpiCard label="Highest demand" value={hi ? fmtMW(hi[1]) : "-"} tag="Peak" note={hi ? fmtTime(hi[0]) : ""} />
          <KpiCard label="Average demand" value={avg != null ? fmtMW(avg) : "-"} note={`${rows.length} hourly records`} />
          <KpiCard label="Lowest demand" value={lo ? fmtMW(lo[1]) : "-"} tag="Low" note={lo ? fmtTime(lo[0]) : ""} />
        </div>

        <ChartCard title={`Daily demand (${range[0]} to ${range[1]})`} subtitle="The blue line is the average for each day, the red dashed line is the day's highest hour.">
          {daily.length === 0 ? (
            <p className="text-sm text-slate-500">No data in this range.</p>
          ) : (
            <div className="h-72 w-full">
              <ResponsiveContainer>
                <LineChart data={daily} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
                  <CartesianGrid stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="date" tickFormatter={(d) => String(d).slice(5)} tick={{ fontSize: 11, fill: "#64748b" }} minTickGap={30} />
                  <YAxis tickFormatter={fmtK} tick={{ fontSize: 11, fill: "#64748b" }} width={44} domain={["auto", "auto"]} />
                  <Tooltip formatter={(v) => [`${fmtNum(Number(v))} MW`]} />
                  <Legend verticalAlign="top" height={30} />
                  <Line type="monotone" dataKey="avg" name="Daily average" stroke="#2563eb" strokeWidth={2.5} dot={daily.length < 40} isAnimationActive={false} />
                  <Line type="monotone" dataKey="peak" name="Daily peak" stroke="#dc2626" strokeWidth={2} strokeDasharray="4 4" dot={daily.length < 40} isAnimationActive={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>

        <ChartCard
          title="Records"
          subtitle={`Latest ${latest.length} of ${rows.length} hourly records in this period`}
          action={
            <button
              onClick={() => downloadCsv(`gridcast_historical_${range[0]}_to_${range[1]}.csv`, ["timestamp", "demand_mw"], rows.map(([t, v]) => [t, v]))}
              className="rounded-md border border-blue-600 px-3 py-1.5 text-sm font-medium text-blue-600 hover:bg-blue-50"
            >
              Export CSV
            </button>
          }
        >
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-slate-600">
                <tr>
                  <th className="px-4 py-2 font-semibold">Time</th>
                  <th className="px-4 py-2 font-semibold">Demand</th>
                </tr>
              </thead>
              <tbody>
                {latest.map(([t, v]) => (
                  <tr key={t} className="border-t border-slate-100">
                    <td className="px-4 py-2 font-mono text-xs text-slate-600">{fmtTime(t)}</td>
                    <td className="px-4 py-2 font-bold">{fmtNum(v)} MW</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </ChartCard>
      </div>
    </AppLayout>
  );
}
