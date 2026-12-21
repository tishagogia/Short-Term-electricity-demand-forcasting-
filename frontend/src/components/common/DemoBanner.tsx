import type { DataSource } from "@/types/grid";

export default function DemoBanner({
  source,
  message,
}: {
  source: DataSource;
  message?: string;
}) {
  if (source === "model") {
    return message ? <p className="mb-5 text-xs text-slate-400">{message}</p> : null;
  }
  return (
    <div className="mb-5 flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-2.5 text-sm text-amber-800">
      <span className="font-bold">i</span>
      Illustrative sample data. Run src\export_dashboard_data.py to load real results from the trained models.
    </div>
  );
}
