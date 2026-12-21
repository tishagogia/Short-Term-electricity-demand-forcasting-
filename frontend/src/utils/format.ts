export const fmtNum = (v: number) => Math.round(v).toLocaleString("en-IN");
export const fmtMW = (v: number) => `${fmtNum(v)} MW`;
export const fmtTime = (iso: string) => iso.replace("T", " ").slice(0, 16);
export const fmtShort = (iso: string) => iso.slice(5, 16).replace("T", " ");
export const fmtK = (v: number) => `${Math.round(v / 1000)}k`;

export function downloadCsv(
  filename: string,
  header: string[],
  rows: (string | number)[][]
) {
  const csv = [header, ...rows].map((r) => r.join(",")).join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}
