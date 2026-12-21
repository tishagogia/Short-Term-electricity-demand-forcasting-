// Data access layer. Reads the JSON files written by src/export_dashboard_data.py
// (frontend/public/data/*.json). If they are missing it falls back to mockData.
import type {
  ForecastFile,
  HistoryData,
  ModelId,
  ModelMetrics,
  Result,
} from "@/types/grid";
import { mockForecastFile, mockHistory } from "./mockData";

const cache = new Map<string, unknown>();

async function loadJson<T>(path: string): Promise<T | null> {
  if (cache.has(path)) return cache.get(path) as T;
  try {
    const res = await fetch(path, { cache: "no-store" });
    if (!res.ok) return null;
    const data = (await res.json()) as T;
    cache.set(path, data);
    return data;
  } catch {
    return null;
  }
}

export async function getForecastFile(model: ModelId): Promise<Result<ForecastFile>> {
  const d = await loadJson<ForecastFile>(`/data/forecast_${model}.json`);
  return d ? { data: d, source: "model" } : { data: mockForecastFile(model), source: "mock" };
}

export async function getHistory(): Promise<Result<HistoryData>> {
  const d = await loadJson<HistoryData>("/data/history.json");
  return d ? { data: d, source: "model" } : { data: mockHistory(), source: "mock" };
}

export async function getMetrics(): Promise<Result<ModelMetrics[]>> {
  const d = await loadJson<ModelMetrics[]>("/data/metrics.json");
  return d ? { data: d, source: "model" } : { data: [], source: "mock" };
}
