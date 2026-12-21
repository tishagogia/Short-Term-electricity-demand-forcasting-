import type { Outlook } from "@/utils/outlook";
import { fmtMW, fmtNum } from "@/utils/format";

function Tile({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="rounded-xl bg-white/15 p-4">
      <p className="text-xs font-medium uppercase tracking-wide text-blue-100">{label}</p>
      <p className="mt-1 text-xl font-bold sm:text-2xl">{value}</p>
      {sub && <p className="mt-0.5 text-xs text-blue-100">{sub}</p>}
    </div>
  );
}

export default function OutlookHero({
  outlook,
  hours,
  modelLabel,
}: {
  outlook: Outlook;
  hours: number;
  modelLabel: string;
}) {
  const o = outlook;
  return (
    <section className="rounded-2xl bg-gradient-to-br from-blue-700 to-blue-500 p-6 text-white shadow-md">
      <p className="text-xs font-semibold uppercase tracking-widest text-blue-100">
        Next {hours} {hours === 1 ? "hour" : "hours"} · {modelLabel} forecast
      </p>
      <h2 className="mt-2 text-xl font-bold leading-snug sm:text-2xl">{o.headline}</h2>
      <ul className="mt-3 space-y-1 text-sm text-blue-50">
        {o.lines.map((l) => (
          <li key={l} className="flex gap-2"><span aria-hidden>•</span><span>{l}</span></li>
        ))}
      </ul>
      <div className="mt-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Tile label="Demand now" value={fmtMW(o.now)} sub={`at ${o.nowTs.slice(11, 16)}`} />
        <Tile label="Expected peak" value={fmtMW(o.peak.predicted)} sub={`around ${o.when(o.peak.timestamp)}`} />
        <Tile label="Expected low" value={fmtMW(o.low.predicted)} sub={`around ${o.when(o.low.timestamp)}`} />
        <Tile label="Likely range at peak" value={`${fmtNum(o.peak.lower / 1000)}k to ${fmtNum(o.peak.upper / 1000)}k`} sub="MW, 80% chance" />
      </div>
    </section>
  );
}
