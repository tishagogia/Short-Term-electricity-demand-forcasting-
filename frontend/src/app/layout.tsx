import type { Metadata } from "next";
import "./globals.css";

// Each page wraps itself in <AppLayout> (header + sidebar), so nothing else is needed here.
export const metadata: Metadata = {
  title: "GridCast",
  description: "Short-term electricity demand forecasting dashboard for India",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
