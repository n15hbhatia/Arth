"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Badge, Button, Empty, PageHeader, Panel } from "../../components/ui";
import { api, useApi } from "../../lib/api";
import { LABELS, n } from "../../lib/format";

type F = { field: string; op: string; value: number | string };
const COLS = ["mcap_cr", "pe", "peg", "roce_avg_5", "roce_trend", "rev_cagr_5", "profit_cagr_5", "de", "cash_conversion_5", "promoter_latest"];
const FRAMEWORK_FILTERS: Record<string, F[]> = {
  "Buffett-style quality": [{ field: "roce_avg_5", op: ">", value: 15 }, { field: "de", op: "<", value: 0.5 }, { field: "fcf_positive_ratio", op: ">=", value: 0.8 }],
  "Lynch GARP": [{ field: "peg", op: "<", value: 1.5 }, { field: "profit_cagr_5", op: ">", value: 15 }],
  "Graham value": [{ field: "pe", op: "<", value: 15 }, { field: "pb", op: "<", value: 1.5 }],
  "QGLP-ish": [{ field: "roce_avg_5", op: ">", value: 18 }, { field: "profit_cagr_5", op: ">", value: 15 }, { field: "peg", op: "<", value: 2 }],
};

export default function Screener() {
  const meta = useApi("/screen/fields");
  const [filters, setFilters] = useState<F[]>([{ field: "roce_avg_5", op: ">", value: 15 }]);
  const [preset, setPreset] = useState<string>("");
  const [sort, setSort] = useState("roce_avg_5");
  const [res, setRes] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);

  const run = async (f = filters, p = preset) => {
    setErr(null);
    try { setRes(await api("/screen", { method: "POST", body: JSON.stringify({ filters: f.map((x) => ({ ...x, value: x.field === "mcap_bucket" ? x.value : Number(x.value) })), preset: p || null, sort }) })); }
    catch (e: any) { setErr(e.message); }
  };
  useEffect(() => { run(); /* eslint-disable-next-line */ }, [sort]);

  const fields = meta.data?.fields || {};
  return (
    <div>
      <PageHeader title="Stock Screener" sub="Filter on fundamentals, valuation, growth and financial health. Companies missing a metric are excluded, not assumed to pass." />
      <div className="grid grid-cols-12 gap-3 p-6">
        <Panel className="col-span-4" title="Filters">
          <div className="space-y-2">
            {filters.map((f, i) => (
              <div key={i} className="flex gap-1.5">
                <select value={f.field} onChange={(e) => setFilters(filters.map((x, j) => j === i ? { ...x, field: e.target.value } : x))} className="min-w-0 flex-1">
                  {Object.entries(fields).map(([k, l]: any) => <option key={k} value={k}>{l}</option>)}
                  <option value="mcap_bucket">Market-cap bucket</option>
                </select>
                <select value={f.op} onChange={(e) => setFilters(filters.map((x, j) => j === i ? { ...x, op: e.target.value } : x))} className="w-[56px]">
                  {[">", ">=", "<", "<=", "==", "!="].map((o) => <option key={o}>{o}</option>)}
                </select>
                <input value={f.value} onChange={(e) => setFilters(filters.map((x, j) => j === i ? { ...x, value: e.target.value } : x))} className="w-[80px]" />
                <Button kind="ghost" onClick={() => setFilters(filters.filter((_, j) => j !== i))}>×</Button>
              </div>
            ))}
            <div className="flex gap-2 pt-1">
              <Button onClick={() => setFilters([...filters, { field: "de", op: "<", value: 1 }])}>+ Filter</Button>
              <Button kind="primary" onClick={() => run()}>Run screen</Button>
            </div>
          </div>
          <div className="mt-5 label">Presets</div>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {Object.entries(meta.data?.presets || {}).map(([k, l]: any) => (
              <button key={k} onClick={() => { setPreset(k); setFilters([]); run([], k); }} className={`border px-2 py-1 text-[11.5px] ${preset === k ? "border-accent text-accent" : "border-line text-muted hover:text-ink"}`}>{l}</button>
            ))}
          </div>
          <div className="mt-4 label">Investor framework filters</div>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {Object.entries(FRAMEWORK_FILTERS).map(([k, f]) => (
              <button key={k} onClick={() => { setPreset(""); setFilters(f); run(f, ""); }} className="border border-line px-2 py-1 text-[11.5px] text-muted hover:border-accent hover:text-ink">{k}</button>
            ))}
          </div>
        </Panel>

        <Panel className="col-span-8" pad={false} title={res ? `${res.count} of ${res.universe} companies` : "Results"}
          right={<select value={sort} onChange={(e) => setSort(e.target.value)} className="!py-0.5 text-[11.5px]">{COLS.map((c) => <option key={c} value={c}>Sort: {LABELS[c] || c}</option>)}</select>}>
          {err && <div className="p-3 text-neg">{err}</div>}
          {res?.results?.length ? (
            <div className="overflow-x-auto">
              <table className="tbl">
                <thead><tr><th>Company</th><th>Sector</th>{COLS.map((c) => <th key={c} className="r">{LABELS[c] || c}</th>)}<th className="r">Flags</th></tr></thead>
                <tbody>
                  {res.results.map((r: any) => (
                    <tr key={r.symbol}>
                      <td><Link href={`/stock/${r.symbol}`} className="num text-accent">{r.symbol}</Link> {r.synthetic && <Badge kind="neg">demo</Badge>}{r.partial && <Badge kind="info">screen export</Badge>}<div className="text-[11.5px] text-muted">{r.name}</div></td>
                      <td className="text-[12px] text-muted">{r.sector}<div className="text-faint">{r.mcap_bucket}</div></td>
                      {COLS.map((c) => <td key={c} className="r num">{n(r[c], c === "mcap_cr" ? 0 : 1)}</td>)}
                      <td className={`r num ${r.high_flags ? "text-neg" : r.red_flags ? "text-warn" : "text-muted"}`}>{r.red_flags ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : <Empty>No matches. Loosen a filter.</Empty>}
        </Panel>
      </div>
    </div>
  );
}
