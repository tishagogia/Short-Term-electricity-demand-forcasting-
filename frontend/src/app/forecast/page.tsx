"use client";

import { useEffect, useMemo, useState } from "react";
import AppLayout from "@/components/layout/AppLayout";
import PageHeader from "@/components/common/PageHeader";
import OutlookHero from "@/components/forecast/OutlookHero";
import { buildOutlook, usualProfile } from "@/utils/outlook";
import { getHistory } from "@/services/gridApi";
import ChartCard from "@/components/common/ChartCard";
import DemoBanner from "@/components/common/DemoBanner";
import ForecastChart from "@/components/forecast/ForecastChart";
import ForecastTable from "@/components/forecast/ForecastTable";
import { getForecastFile } from "@/services/gridApi";
import type {
  DataSource,
  DemandPoint,
  ForecastFile,
  ForecastPoint,
  ModelId,
} from "@/types/grid";
import { downloadCsv, fmtNum, fmtTime } from "@/utils/format";

const MODELS: { id: ModelId; label: string; short: string }[] = [
  { id: "xgboost", label: "XGBoost Regressor", short: "XGBoost" },
  { id: "lstm", label: "LSTM Network", short: "LSTM" },
];
const HORIZONS = [1, 3, 6, 12];

interface Applied {
  short: string;
  horizon: number;
  origin: string;
  history: DemandPoint[];
  forecast: ForecastPoint[];
  source: DataSource;
  intervalNote: string;
}

export default function ForecastPage() {
  const [model, setModel] = useState<ModelId>("xgboost");
  const [horizon, setHorizon] = useState(6);
  const [origin, setOrigin] = useState("");
  const [file, setFile] = useState<ForecastFile | null>(null);
  const [source, setSource] = useState<DataSource>("mock");
  const [applied, setApplied] = useState<Applied | null>(null);
  const [usual, setUsual] = useState<number[] | null>(null);

  useEffect(() => {
    getHistory().then((r) => setUsual(usualProfile(r.data.hourly)));
  }, []);

  // load the forecast file of the selected model
  useEffect(() => {
    getForecastFile(model).then((r) => {
      setFile(r.data);
      setSource(r.source);
      setOrigin((o) => (r.data.origins.some((x) => x.origin === o) ? o : r.data.origins[0].origin));
    });
  }, [model]);

  function build(f: ForecastFile, src: DataSource, org: string, h: number): Applied | null {
    const o = f.origins.find((x) => x.origin === org);
    if (!o) return null;
    return {
      short: MODELS.find((m) => m.id === f.model)?.short ?? f.label,
      horizon: h,
      origin: org,
      history: o.history,
      forecast: o.forecast.slice(0, h * 4),
      source: src,
      intervalNote: f.intervalNote,
    };
  }

  // first forecast is shown automatically
  useEffect(() => {
    if (file && origin && !applied) setApplied(build(file, source, origin, horizon));
  }, [file, origin]); // eslint-disable-line react-hooks/exhaustive-deps

  function generate() {
    if (file && origin) setApplied(build(file, source, origin, horizon));
  }

  const rows = applied?.forecast ?? [];
  const outlook = useMemo(
    () => (applied ? buildOutlook(applied.history, applied.forecast, usual) : null),
    [applied, usual]
  );
  const stride = (applied?.horizon ?? 6) <= 3 ? 2 : 4;
  const tableRows = rows.filter((_, i) => (i + 1) % stride === 0);
  const withActual = rows.filter((r) => r.actual != null);
  const mae = withActual.length
    ? withActual.reduce((s, r) => s + Math.abs(r.predicted - (r.actual as number)), 0) / withActual.length
    : null;

  return (
    <AppLayout>
    <div className="space-y-5">
      <PageHeader title="Demand Forecast" subtitle="Choose how far ahead, which model, and when the forecast was made" />
      <DemoBanner
        source={source}
        message="Real results: forecasts made by the trained models on the held-out test period (Aug-Sep 2022), replayed from the saved predictions."
      />

      <ChartCard title="Forecast Parameters">
        <div className="grid gap-4 md:grid-cols-4 md:items-end">
          <label className="text-xs font-semibold uppercase text-slate-500">
            Forecast horizon
            <select value={horizon} onChange={(e) => setHorizon(Number(e.target.value))} className="mt-1 block w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm font-normal normal-case text-slate-900">
              {HORIZONS.map((h) => (
                <option key={h} value={h}>{h} {h === 1 ? "Hour" : "Hours"} Ahead</option>
              ))}
            </select>
          </label>
          <label className="text-xs font-semibold uppercase text-slate-500">
            Model architecture
            <select value={model} onChange={(e) => setModel(e.target.value as ModelId)} className="mt-1 block w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm font-normal normal-case text-slate-900">
              {MODELS.map((m) => (
                <option key={m.id} value={m.id}>{m.label}</option>
              ))}
            </select>
          </label>
          <label className="text-xs font-semibold uppercase text-slate-500">
            Forecast origin
            <select value={origin} onChange={(e) => setOrigin(e.target.value)} className="mt-1 block w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm font-normal normal-case text-slate-900">
              {file?.origins.map((o) => (
                <option key={o.origin} value={o.origin}>{fmtTime(o.origin)}</option>
              ))}
            </select>
          </label>
          <button onClick={generate} className="rounded-md bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700">
            Generate Forecast
          </button>
        </div>
      </ChartCard>

      {applied && (
        <>
          {outlook && <OutlookHero outlook={outlook} hours={applied.horizon} modelLabel={applied.short} />}
          <ChartCard
            title={`Forecast with likely range (${applied.short}, next ${applied.horizon} h)`}
            subtitle={`Forecast made at ${fmtTime(applied.origin)}. The orange band is the range demand is likely to stay within.`}
          >
            <ForecastChart history={applied.history} forecast={applied.forecast} historyHours={Math.max(6, applied.horizon)} />
          </ChartCard>

          <ChartCard
            title="Forecast values"
            subtitle={`${mae != null ? `On this forecast the average miss was ${fmtNum(mae)} MW. ` : ""}${applied.intervalNote}`}
            action={
              <button
                onClick={() =>
                  downloadCsv(
                    `gridcast_forecast_${applied.short}_${applied.horizon}h.csv`,
                    ["timestamp", "predicted_mw", "lower_mw", "upper_mw", "actual_mw"],
                    applied.forecast.map((r) => [r.timestamp, r.predicted, r.lower, r.upper, r.actual ?? ""])
                  )
                }
                className="rounded-md border border-blue-600 px-3 py-1.5 text-sm font-medium text-blue-600 hover:bg-blue-50"
              >
                Export CSV
              </button>
            }
          >
            <ForecastTable rows={tableRows} />
          </ChartCard>
        </>
      )}
    </div>
    </AppLayout>
  );
}
