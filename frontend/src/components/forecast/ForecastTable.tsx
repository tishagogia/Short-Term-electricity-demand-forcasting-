import type { ForecastPoint } from "@/types/grid";
import { fmtNum, fmtTime } from "@/utils/format";

export default function ForecastTable({ rows }: { rows: ForecastPoint[] }) {
  const hasActual = rows.some((r) => r.actual != null);
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="bg-slate-50 text-slate-600">
          <tr>
            <th className="px-4 py-2 font-semibold">Timestamp</th>
            <th className="px-4 py-2 font-semibold">Predicted Demand (MW)</th>
            <th className="px-4 py-2 font-semibold">Lower Bound (MW)</th>
            <th className="px-4 py-2 font-semibold">Upper Bound (MW)</th>
            {hasActual && <th className="px-4 py-2 font-semibold">Actual (MW)</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.timestamp} className="border-t border-slate-100">
              <td className="px-4 py-2 font-mono text-xs text-slate-600">{fmtTime(r.timestamp)}</td>
              <td className="px-4 py-2 font-bold text-orange-600">{fmtNum(r.predicted)} MW</td>
              <td className="px-4 py-2 text-slate-500">{fmtNum(r.lower)} MW</td>
              <td className="px-4 py-2 text-slate-500">{fmtNum(r.upper)} MW</td>
              {hasActual && (
                <td className="px-4 py-2 text-slate-700">
                  {r.actual != null ? `${fmtNum(r.actual)} MW` : "-"}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
