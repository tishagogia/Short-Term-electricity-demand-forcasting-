"use client";

import { useEffect, useMemo, useState } from "react";
import AppLayout from "@/components/layout/AppLayout";
import ChartCard from "@/components/common/ChartCard";
import DemoBanner from "@/components/common/DemoBanner";
import PageHeader from "@/components/common/PageHeader";
import Pills from "@/components/common/Pills";
import ForecastChart from "@/components/forecast/ForecastChart";
import HourlyStrip from "@/components/forecast/HourlyStrip";
import OutlookHero from "@/components/forecast/OutlookHero";
import { getForecastFile, getHistory, getMetrics } from "@/services/gridApi";
import type { DataSource, ForecastFile, HistoryData, ModelId, ModelMetrics } from "@/types/grid";
import { fmtTime } from "@/utils/format";
import { buildOutlook, usualProfile } from "@/utils/outlook";

const MODELS: { id: ModelId; label: string }[] = [
  { id: "xgboost", label: "XGBoost" },
  { id: "lstm", label: "LSTM" },
];

export default function OverviewPage() {
  const [model, setModel] = useState<ModelId>("xgboost");
  const [file, setFile] = useState<ForecastFile | null>(null);
  const [origin, setOrigin] = useState("");
  const [history, setHistory] = useState<HistoryData | null>(null);
  const [metrics, setMetrics] = useState<ModelMetrics[]>([]);
  const [source, setSource] = useState<DataSource>("mock");

  useEffect(() => {
    getHistory().then((r) => setHistory(r.data));
    getMetrics().then((r) => setMetrics(r.data));
  }, []);

  useEffect(() => {
    getForecastFile(model).then((r) => {
      setFile(r.data);
      setSource(r.source);
      setOrigin((o) => (r.data.origins.some((x) => x.origin === o) ? o : r.data.origins[0].origin));
    });
  }, [model]);

  const sel = file?.origins.find((o) => o.origin === origin) ?? null;
  const usual = useMemo(() => (history ? usualProfile(history.hourly) : null), [history]);
  const outlook = useMemo(
    () => (sel ? buildOutlook(sel.history, sel.forecast, usual) : null),
    [sel, usual]
  );
  const mine = metrics.find((m) => m.model.toLowerCase() === model);
  const yesterday = metrics.find((m) => m.model === "Same time yesterday");
  const last = metrics.find((m) => m.model === "Last value");
  const modelLabel = MODELS.find((m) => m.id === model)?.label ?? "";

  return (
    <AppLayout>
      <PageHeader
        title="Next 12 hours"
        subtitle="What the grid demand is expected to do, in plain words"
        action={<Pills options={MODELS} value={model} onChange={setModel} />}
      />
      <DemoBanner
        source={source}
        message="Forecasts come from the trained models, replayed on the held-out test period (Aug-Sep 2022)."
      />

      <div className="space-y-5">
        <label className="flex flex-wrap items-center gap-2 text-sm text-slate-600">
          Forecast made at
          <select
            value={origin}
            onChange={(e) => setOrigin(e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-900"
          >
            {file?.origins.map((o) => (
              <option key={o.origin} value={o.origin}>{fmtTime(o.origin)}</option>
            ))}
          </select>
        </label>

        {outlook && sel ? (
          <>
            <OutlookHero outlook={outlook} hours={12} modelLabel={modelLabel} />

            <ChartCard
              title="Demand: the last 12 hours and the next 12 hours"
              subtitle="The shaded orange band is the range demand is likely to stay within (about 8 times out of 10)."
            >
              <ForecastChart history={sel.history} forecast={sel.forecast} historyHours={12} />
            </ChartCard>

            <ChartCard title="Hour by hour" subtitle="Expected demand every hour, and how it compares with a usual day at that time.">
              <HourlyStrip tiles={outlook.tiles} when={outlook.when} />
            </ChartCard>
          </>
        ) : (
          <p className="text-slate-500">Loading...</p>
        )}

        {mine && (
          <ChartCard title="How accurate is this?" subtitle="Measured on 2 months of data the model never saw while learning.">
            <p className="text-sm leading-relaxed text-slate-700">
              On average the {modelLabel} forecast is off by about <b>{mine.mape.toFixed(1)}%</b>. For a demand of 200,000 MW
              that is roughly <b>{Math.round(mine.mape * 2000).toLocaleString("en-IN")} MW</b>.
              {yesterday && last && (
                <>
                  {" "}Simple guesses do worse: assuming &quot;same as this time yesterday&quot; is off by {yesterday.mape.toFixed(1)}%, and
                  assuming &quot;same as right now&quot; is off by {last.mape.toFixed(1)}%.
                </>
              )}
            </p>
          </ChartCard>
        )}
      </div>
    </AppLayout>
  );
}
