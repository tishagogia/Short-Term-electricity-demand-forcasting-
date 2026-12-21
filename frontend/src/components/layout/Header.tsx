import StatusBadge from "../common/StatusBadge";

export default function Header() {
  return (
    <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-slate-200 bg-white/90 px-4 backdrop-blur md:px-6">
      <div className="flex items-center gap-2.5">
        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-orange-500">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="white" aria-hidden>
            <path d="M13 2 4 14h6l-1 8 9-12h-6l1-8z" />
          </svg>
        </span>
        <div className="leading-tight">
          <p className="text-base font-bold text-slate-900">GridCast</p>
          <p className="hidden text-[11px] text-slate-500 sm:block">Short-term electricity demand forecasting, India</p>
        </div>
      </div>
      <StatusBadge label="System Ready" tone="green" dot />
    </header>
  );
}
