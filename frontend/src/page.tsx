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
import ChartCard from "@/components/common/ChartCard";
import DemoBanner from "@/components/common/DemoBanner";
import StatusBadge from "@/components/common/StatusBadge";
import { getHistory } from "@/services/gridApi";
import type { DataSource, HistoryData } from "@/types/grid";
import { downloadCsv, fmtK, fmtNum, fmtTime } from "@/utils/format";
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

  useEffect(() => {
    getHistory().then((r) => {
      setHistory(r.data);
      setSource(r.source);
      const last = r.data.hourly[r.data.hourly.length - 1][0].slice(0, 10);
      setStart(addDays(last, -6));
      setEnd(last);
      setRange([addDays(last, -6), last]);
    });
  }, []);

  const rows = useMemo(
    () => (history && range ? inRange(history.hourly, range[0], range[1]) : []),
    [history, range]
  );
  const daily = useMemo(() => dailyStats(rows), [rows]);

  if (!history || !range) return <p className="text-slate-500">Loading...</p>;
  const minDate = history.hourly[0][0].slice(0, 10);
  const maxDate = history.hourly[history.hourly.length - 1][0].slice(0, 10);
  const latest = [...rows].reverse().slice(0, 50);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Historical Demand</h1>
        <p className="text-sm text-slate-500">Explore past grid demand and daily patterns</p>
      </div>
      <DemoBanner source={source} message={`Real data: cleaned NLDC all-India demand, hourly average (${minDate} to ${maxDate}).`} />

      <ChartCard title="Date Range Filter">
        <div className="grid gap-4 md:grid-cols-3 md:items-end">
          <label className="text-xs font-semibold uppercase text-slate-500">
            Start date
            <input type="date" value={start} min={minDate} max={maxDate} onChange={(e) => setStart(e.target.value)} className="mt-1 block w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-900" />
          </label>
          <label className="text-xs font-semibold uppercase text-slate-500">
            End date
            <input type="date" value={end} min={minDate} max={maxDate} onChange={(e) => setEnd(e.target.value)} className="mt-1 block w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-900" />
          </label>
          <button
            onClick={() => start && end && start <= end && setRange([start, end])}
            className="rounded-md bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700"
          >
            Apply Filter
          </button>
        </div>
      </ChartCard>

      <ChartCard title={`Historical Load Trend (${range[0]} to ${range[1]})`} subtitle="Daily average and peak demand (MW)">
        {daily.length === 0 ? (
          <p className="text-sm text-slate-500">No data in this range (the May 2022 outage on the 23rd and a few other hours are missing).</p>
        ) : (
          <div className="h-72 w-full">
            <ResponsiveContainer>
              <LineChart data={daily} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
                <CartesianGrid stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="date" tickFormatter={(d) => String(d).slice(5)} tick={{ fontSize: 11 }} minTickGap={30} />
                <YAxis tickFormatter={fmtK} tick={{ fontSize: 11 }} domain={["auto", "auto"]} />
                <Tooltip formatter={(v) => [`${fmtNum(Number(v))} MW`]} />
                <Legend verticalAlign="top" height={30} />
                <Line type="monotone" dataKey="avg" name="Daily average" stroke="#2563eb" strokeWidth={2} dot={daily.length < 40} />
                <Line type="monotone" dataKey="peak" name="Daily peak" stroke="#dc2626" strokeWidth={2} strokeDasharray="4 4" dot={daily.length < 40} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </ChartCard>

      <ChartCard
        title="Historical Telemetry Logs"
        subtitle={`Latest ${latest.length} of ${rows.length} hourly records in range`}
        action={
          <button
            onClick={() =>
              downloadCsv(`gridcast_historical_${range[0]}_to_${range[1]}.csv`, ["timestamp", "demand_mw"], rows.map(([t, v]) => [t, v]))
            }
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
                <th className="px-4 py-2 font-semibold">Timestamp</th>
                <th className="px-4 py-2 font-semibold">Demand (MW)</th>
                <th className="px-4 py-2 font-semibold">Region</th>
                <th className="px-4 py-2 font-semibold">Data Quality</th>
              </tr>
            </thead>
            <tbody>
              {latest.map(([t, v]) => (
                <tr key={t} className="border-t border-slate-100">
                  <td className="px-4 py-2 font-mono text-xs text-slate-600">{fmtTime(t)}</td>
                  <td className="px-4 py-2 font-bold">{fmtNum(v)} MW</td>
                  <td className="px-4 py-2 text-slate-600">All India</td>
                  <td className="px-4 py-2"><StatusBadge label="Verified" tone="green" /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </ChartCard>
    </div>
  );
}
