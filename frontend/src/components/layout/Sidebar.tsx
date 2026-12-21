"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/", label: "Overview", hint: "Next 12 hours" },
  { href: "/forecast", label: "Demand Forecast", hint: "Choose model and time" },
  { href: "/insights", label: "Demand Insights", hint: "Typical day, accuracy" },
  { href: "/historical", label: "Historical Demand", hint: "Past demand" },
];

export default function Sidebar() {
  const pathname = usePathname();
  return (
    <nav className="flex gap-1 overflow-x-auto border-b border-slate-200 bg-white p-3 md:min-h-[calc(100vh-3.5rem)] md:w-60 md:shrink-0 md:flex-col md:border-b-0 md:border-r">
      {LINKS.map((l) => {
        const active = pathname === l.href;
        return (
          <Link
            key={l.href}
            href={l.href}
            className={`whitespace-nowrap rounded-lg border-l-4 px-3 py-2 ${
              active
                ? "border-blue-600 bg-blue-50 text-blue-700"
                : "border-transparent text-slate-600 hover:bg-slate-50"
            }`}
          >
            <span className="block text-sm font-semibold">{l.label}</span>
            <span className="hidden text-xs text-slate-400 md:block">{l.hint}</span>
          </Link>
        );
      })}
    </nav>
  );
}
