export type ModelId = "xgboost" | "lstm";
export type DataSource = "model" | "mock";

export interface Result<T> {
  data: T;
  source: DataSource;
}

export interface DemandPoint {
  timestamp: string; // "2022-09-30T12:00:00"
  demand: number; // MW
}

export interface ForecastPoint {
  timestamp: string;
  predicted: number;
  lower: number;
  upper: number;
  actual?: number | null; // known when we replay the test period
}

export interface ForecastOrigin {
  origin: string; // forecast origin time
  history: DemandPoint[]; // previous 24 h (15-min steps)
  forecast: ForecastPoint[]; // 48 steps = 12 h
}

export interface ForecastFile {
  model: ModelId;
  label: string;
  intervalNote: string;
  origins: ForecastOrigin[];
}

export interface HistoryData {
  hourly: [string, number][]; // [timestamp, demand MW]
}

export interface DailyStat {
  date: string;
  avg: number;
  peak: number;
}

export interface PeriodStat {
  period: string;
  avgLoad: number;
}

export interface ModelMetrics {
  model: string;
  mape: number;
  mae: number;
  rmse: number;
  r2: number;
  mase: number;
  isModel: boolean; // false = naive benchmark
}
