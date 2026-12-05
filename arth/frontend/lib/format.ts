export const LABELS: Record<string, string> = {
  mcap_cr: "Market cap (₹ cr)", pe: "P/E", pb: "P/B", ev_ebitda: "EV/EBITDA", peg: "PEG", ps: "P/S", fcf_yield: "FCF yield %",
  roce_avg_5: "ROCE 5y avg %", roe_avg_5: "ROE 5y avg %", roce_latest: "ROCE %", de: "Debt/Equity", rev_cagr_5: "Sales CAGR 5y %",
  rev_cagr_3: "Sales CAGR 3y %", profit_cagr_5: "Profit CAGR 5y %", profit_cagr_3: "Profit CAGR 3y %", opm_latest: "OPM %",
  cash_conversion_5: "Cash conversion", promoter_latest: "Promoter %", pledged: "Pledged %", interest_coverage: "Interest cover",
  roce_trend: "ROCE trend", opm_trend: "OPM trend", fcf_positive_ratio: "FCF>0 share", fii_dii_change: "Inst. Δ pp",
  share_cagr_5: "Share CAGR %", price: "Price", div_yield: "Div yield %",
};

export function n(v: any, d = 1): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  if (typeof v !== "number") return String(v);
  const a = Math.abs(v);
  if (a >= 1e5) return v.toLocaleString("en-IN", { maximumFractionDigits: 0 });
  return v.toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d });
}
export const pct = (v: any, d = 1) => (v === null || v === undefined ? "—" : `${n(v, d)}%`);
export const inr = (v: any, d = 0) => (v === null || v === undefined ? "—" : `₹${n(v, d)}`);
export const signed = (v: any, d = 2) => (v === null || v === undefined ? "—" : `${v > 0 ? "+" : ""}${n(v, d)}`);
export const tone = (v: any) => (v === null || v === undefined ? "text-muted" : v > 0 ? "text-pos" : v < 0 ? "text-neg" : "text-muted");
export function scoreTone(s: number | null | undefined) {
  if (s === null || s === undefined) return "text-faint";
  return s >= 7 ? "text-pos" : s >= 4.5 ? "text-warn" : "text-neg";
}
export function fmtDate(s?: string | null) {
  if (!s) return "—";
  const d = new Date(s);
  return Number.isNaN(d.getTime()) ? s : d.toLocaleString("en-IN", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}
