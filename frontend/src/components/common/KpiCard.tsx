import StatusBadge from "./StatusBadge";

export default function KpiCard({
  label,
  value,
  tag,
  note,
}: {
  label: string;
  value: string;
  tag?: string;
  note?: string;
}) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-start justify-between gap-2">
        <p className="text-sm text-slate-500">{label}</p>
        {tag && <StatusBadge label={tag} tone="blue" />}
      </div>
      <p className="mt-2 text-3xl font-bold text-slate-900">{value}</p>
      {note && <p className="mt-3 text-xs text-slate-400">{note}</p>}
    </div>
  );
}
