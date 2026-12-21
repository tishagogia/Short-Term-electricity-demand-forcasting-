import type { Level, Tile } from "@/utils/outlook";
import { fmtNum } from "@/utils/format";

const LEVEL: Record<Level, { text: string; cls: string }> = {
  above: { text: "Above usual", cls: "bg-rose-50 text-rose-700" },
  usual: { text: "Usual", cls: "bg-emerald-50 text-emerald-700" },
  below: { text: "Below usual", cls: "bg-sky-50 text-sky-700" },
  na: { text: "", cls: "hidden" },
};

export default function HourlyStrip({ tiles, when }: { tiles: Tile[]; when: (ts: string) => string }) {
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
      {tiles.map((t) => {
        const ring = t.isPeak ? "ring-2 ring-orange-400" : t.isLow ? "ring-2 ring-sky-400" : "";
        return (
          <div key={t.ts} className={`relative rounded-xl border border-slate-200 bg-white p-3 shadow-sm ${ring}`}>
            {(t.isPeak || t.isLow) && (
              <span className={`absolute -top-2 right-2 rounded-full px-2 py-0.5 text-[10px] font-bold text-white ${t.isPeak ? "bg-orange-500" : "bg-sky-500"}`}>
                {t.isPeak ? "PEAK" : "LOW"}
              </span>
            )}
            <p className="text-sm font-semibold text-slate-900">{when(t.ts)}</p>
            <p className="mt-1 text-lg font-bold text-orange-600">{fmtNum(t.predicted)} <span className="text-xs font-medium text-slate-400">MW</span></p>
            <p className="text-xs text-slate-400">{fmtNum(t.lower / 1000)}k to {fmtNum(t.upper / 1000)}k</p>
            <span className={`mt-2 inline-block rounded-full px-2 py-0.5 text-[11px] font-medium ${LEVEL[t.level].cls}`}>
              {LEVEL[t.level].text}
              {t.vsUsualPct != null && t.level !== "usual" ? ` ${t.vsUsualPct > 0 ? "+" : ""}${t.vsUsualPct.toFixed(0)}%` : ""}
            </span>
          </div>
        );
      })}
    </div>
  );
}
