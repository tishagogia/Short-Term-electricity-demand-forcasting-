"use client";

import { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ReferenceDot,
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
import { getHistory, getMetrics } from "@/services/gridApi";
import type { DataSource, HistoryData, ModelMetrics } from "@/types/grid";
import { fmtK, fmtMW, fmtNum } from "@/utils/format";
import { hourlyProfile, inRange, periodStats } from "@/utils/stats";

const START = "2022-08-01"; // test period
const hh = (h: number) => `${String(h).padStart(2, "0")}:00`;

const GLOSSARY = [
  ["MAPE", "Average error as a percentage of demand. 2% means the forecast is typically 2% away from the real value."],
  ["MAE", "Average error in megawatts. The size of a typical miss."],
  ["RMSE", "Like MAE, but big misses count extra. Useful for spotting rare large errors."],
  ["R²", "How much of the ups and downs of demand the forecast captures. 1.0 is perfect, 0 is no better than guessing the average."],
  ["MASE", "Error compared with the simple guess \"same as this time yesterday\". Below 1 means the model beats that guess."],
];

export default function InsightsPage() {
  const [history, setHistory] = useState<HistoryData | null>(null);
  const [metrics, setMetrics] = useState<ModelMetrics[]>([]);
  const [source, setSource] = useState<DataSource>("mock");

  useEffect(() => {
    getHistory().then((r) => {
      setHistory(r.data);
      setSource(r.source);
    });
    getMetrics().then((r) => setMetrics(r.data));
  }, []);

  const end = history ? history.hourly[history.hourly.length - 1][0].slice(0, 10) : "";
  const rows = useMemo(() => (history ? inRange(history.hourly, START, end) : []), [history, end]);
  const prof = useMemo(() => hourlyProfile(rows), [rows]);
  const periods = useMemo(() => periodStats(rows), [rows]);

  if (!history) return <AppLayout><p className="text-slate-500">Loading...</p></AppLayout>;

  const day = prof.map((v, h) => ({ hour: hh(h), demand: v }));
  const peakH = prof.indexOf(Math.max(...prof));
  const minH = prof.indexOf(Math.min(...prof.filter((v) => v > 0)));
  const swing = prof[peakH] - prof[minH];
  const topPeriod = [...periods].sort((a, b) => b.avgLoad - a.avgLoad)[0];
  const lowPeriod = [...periods].sort((a, b) => a.avgLoad - b.avgLoad)[0];
  const bestR2 = Math.max(...metrics.filter((x) => x.isModel).map((x) => x.r2));
  const bestOf = (key: "mape" | "mae" | "rmse" | "mase") => {
    const m = metrics.filter((x) => x.isModel);
    return m.length ? m.reduce((a, b) => (b[key] < a[key] ? b : a)).model : "";
  };

  return (
    <AppLayout>
      <PageHeader title="Demand Insights" subtitle="What a typical day looks like, and how accurate the forecasts are" />
      <DemoBanner source={source} message={`Real data: average day of all-India demand, ${START} to ${end}.`} />

      <div className="space-y-5">
        <div className="grid gap-4 sm:grid-cols-3">
          <KpiCard label="Busiest hour of a typical day" value={fmtMW(prof[peakH])} tag={hh(peakH)} note="Average demand at that hour" />
          <KpiCard label="Quietest hour of a typical day" value={fmtMW(prof[minH])} tag={hh(minH)} note="Average demand at that hour" />
          <KpiCard label="Difference between them" value={`${fmtNum(swing)} MW`} note={`About ${((swing / prof[minH]) * 100).toFixed(0)}% more at the busiest hour`} />
        </div>

        <ChartCard title="A typical day" subtitle="Average demand at each hour. Use it to see when the grid is usually busy.">
          <div className="h-72 w-full">
            <ResponsiveContainer>
              <LineChart data={day} margin={{ top: 12, right: 16, bottom: 0, left: 0 }}>
                <CartesianGrid stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="hour" tick={{ fontSize: 11, fill: "#64748b" }} interval={2} />
                <YAxis tickFormatter={fmtK} tick={{ fontSize: 11, fill: "#64748b" }} width={44} domain={["auto", "auto"]} />
                <Tooltip formatter={(v) => [`${fmtNum(Number(v))} MW`, "Average demand"]} />
                <Line type="monotone" dataKey="demand" stroke="#2563eb" strokeWidth={2.5} dot={false} isAnimationActive={false} />
                <ReferenceDot x={hh(peakH)} y={prof[peakH]} r={6} fill="#ea580c" stroke="#fff" strokeWidth={2} />
                <ReferenceDot x={hh(minH)} y={prof[minH]} r={6} fill="#0ea5e9" stroke="#fff" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <p className="mt-2 text-sm text-slate-600">
            <span className="font-semibold text-orange-600">Orange dot</span>: busiest hour ({hh(peakH)}).{" "}
            <span className="font-semibold text-sky-600">Blue dot</span>: quietest hour ({hh(minH)}).
          </p>
        </ChartCard>

        <ChartCard title="Busy and quiet parts of the day" subtitle="Average demand per block. The highest block is in orange. The axis does not start at zero.">
          <div className="h-72 w-full">
            <ResponsiveContainer>
              <BarChart data={periods} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
                <CartesianGrid stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="period" tick={{ fontSize: 11, fill: "#64748b" }} />
                <YAxis tickFormatter={fmtK} tick={{ fontSize: 11, fill: "#64748b" }} width={44} domain={[(min: number) => Math.floor((min - 15000) / 10000) * 10000, "auto"]} />
                <Tooltip formatter={(v) => [`${fmtNum(Number(v))} MW`, "Average demand"]} />
                <Bar dataKey="avgLoad" radius={[6, 6, 0, 0]} isAnimationActive={false}>
                  {periods.map((p) => (
                    <Cell key={p.period} fill={p.period === topPeriod.period ? "#ea580c" : "#93c5fd"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="mt-2 text-sm text-slate-600">
            Demand is highest in the {topPeriod.period} block (about {fmtMW(topPeriod.avgLoad)}) and lowest in the {lowPeriod.period} block (about {fmtMW(lowPeriod.avgLoad)}).
          </p>
        </ChartCard>

        <ChartCard title="How accurate are the forecasts?" subtitle="Held-out test period (Aug-Sep 2022), all horizons from 15 minutes to 12 hours. Best model value in green.">
          {metrics.length === 0 ? (
            <p className="text-sm text-slate-500">Run src\export_dashboard_data.py to load the model metrics.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-slate-600">
                  <tr>
                    <th className="px-4 py-2 font-semibold">Forecast</th>
                    <th className="px-4 py-2 font-semibold">MAPE (%)</th>
                    <th className="px-4 py-2 font-semibold">MAE (MW)</th>
                    <th className="px-4 py-2 font-semibold">RMSE (MW)</th>
                    <th className="px-4 py-2 font-semibold">R²</th>
                    <th className="px-4 py-2 font-semibold">MASE</th>
                  </tr>
                </thead>
                <tbody>
                  {metrics.map((m) => {
                    const cell = (key: "mape" | "mae" | "rmse" | "mase", text: string) => (
                      <td className={`px-4 py-2 ${m.isModel && bestOf(key) === m.model ? "font-bold text-emerald-700" : ""}`}>{text}</td>
                    );
                    return (
                      <tr key={m.model} className={`border-t border-slate-100 ${m.isModel ? "" : "italic text-slate-400"}`}>
                        <td className="px-4 py-2 font-semibold">{m.isModel ? m.model : `${m.model} (simple guess)`}</td>
                        {cell("mape", m.mape.toFixed(2))}
                        {cell("mae", fmtNum(m.mae))}
                        {cell("rmse", fmtNum(m.rmse))}
                        <td className={`px-4 py-2 ${m.isModel && m.r2 === bestR2 ? "font-bold text-emerald-700" : ""}`}>{m.r2.toFixed(3)}</td>
                        {cell("mase", m.mase.toFixed(2))}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
          <dl className="mt-5 grid gap-3 border-t border-slate-100 pt-4 sm:grid-cols-2">
            {GLOSSARY.map(([k, v]) => (
              <div key={k}>
                <dt className="text-sm font-semibold text-slate-900">{k}</dt>
                <dd className="text-sm text-slate-600">{v}</dd>
              </div>
            ))}
          </dl>
          <p className="mt-3 text-xs text-slate-400">Lower is better, except R². Greyed rows are simple benchmark guesses the models have to beat.</p>
        </ChartCard>
      </div>
    </AppLayout>
  );
}
