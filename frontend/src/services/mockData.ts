// Fallback data used ONLY when /data/*.json (real model results) is not found.
import type {
  ForecastFile,
  ForecastPoint,
  HistoryData,
  ModelId,
} from "@/types/grid";

const pad = (n: number) => String(n).padStart(2, "0");
const iso = (d: Date) =>
  `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}T${pad(
    d.getUTCHours()
  )}:${pad(d.getUTCMinutes())}:00`;

function rng(seed: number) {
  let s = seed;
  return () => (s = (s * 1664525 + 1013904223) % 4294967296) / 4294967296;
}

// smooth daily shape of all-India demand (MW)
const shape = (hour: number) =>
  168000 +
  16000 * Math.sin(((hour - 7) / 24) * 2 * Math.PI) +
  6000 * Math.sin(((hour - 1) / 12) * 2 * Math.PI);

export function mockHistory(): HistoryData {
  const r = rng(7);
  const hourly: [string, number][] = [];
  const start = Date.UTC(2022, 0, 1);
  const end = Date.UTC(2022, 8, 30, 23);
  for (let t = start; t <= end; t += 3600_000) {
    const d = new Date(t);
    const season = 14000 * Math.sin(((t - start) / (end - start)) * Math.PI);
    hourly.push([iso(d), Math.round(shape(d.getUTCHours()) + season + (r() - 0.5) * 4000)]);
  }
  return { hourly };
}

export function mockForecastFile(model: ModelId): ForecastFile {
  const r = rng(model === "xgboost" ? 11 : 23);
  const origin = Date.UTC(2022, 8, 30, 12);
  const history = Array.from({ length: 96 }, (_, i) => {
    const d = new Date(origin - (95 - i) * 900_000);
    return { timestamp: iso(d), demand: Math.round(shape(d.getUTCHours() + d.getUTCMinutes() / 60) + 12000) };
  });
  const forecast: ForecastPoint[] = Array.from({ length: 48 }, (_, i) => {
    const d = new Date(origin + (i + 1) * 900_000);
    const actual = shape(d.getUTCHours() + d.getUTCMinutes() / 60) + 12000;
    const predicted = actual + (r() - 0.5) * 6000;
    return {
      timestamp: iso(d),
      predicted: Math.round(predicted),
      lower: Math.round(predicted * 0.97),
      upper: Math.round(predicted * 1.03),
      actual: Math.round(actual),
    };
  });
  return {
    model,
    label: model === "xgboost" ? "XGBoost" : "LSTM",
    intervalNote: "Illustrative interval (+/-3%)",
    origins: [{ origin: iso(new Date(origin)), history, forecast }],
  };
}
