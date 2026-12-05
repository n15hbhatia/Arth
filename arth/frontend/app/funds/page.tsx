"use client";
import { useEffect, useState } from "react";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Badge, Button, Empty, FreshBadge, Loading, PageHeader, Panel, Stat, SyntheticBanner } from "../../components/ui";
import { api, useApi } from "../../lib/api";
import { n, pct } from "../../lib/format";

const ROWS: [string, string, (v: any) => string][] = [
  ["category", "Category", (v) => v], ["plan", "Plan", (v) => v], ["expense_ratio", "Expense ratio", (v) => pct(v, 2)],
  ["aum_cr", "AUM (₹ cr)", (v) => n(v, 0)], ["manager", "Manager", (v) => v ?? "—"], ["manager_since", "Since", (v) => v ?? "—"],
  ["return_1y", "1Y return", (v) => pct(v)], ["return_3y_cagr", "3Y CAGR", (v) => pct(v)], ["return_5y_cagr", "5Y CAGR", (v) => pct(v)],
  ["benchmark_cagr", "Benchmark CAGR (period)", (v) => pct(v)], ["rolling_beat_benchmark_pct", "Beat benchmark (rolling 1Y)", (v) => pct(v, 0)],
  ["std_dev_ann", "Std dev (ann.)", (v) => pct(v)], ["sharpe", "Sharpe", (v) => n(v, 2)], ["sortino", "Sortino", (v) => n(v, 2)],
  ["max_drawdown", "Max drawdown", (v) => pct(v)], ["beta", "Beta", (v) => n(v, 2)], ["alpha_ann", "Alpha (Jensen, ann.)", (v) => pct(v, 2)],
  ["tracking_error", "Tracking error", (v) => pct(v, 2)], ["information_ratio", "Information ratio", (v) => n(v, 2)],
  ["top5_weight", "Top-5 concentration", (v) => pct(v, 0)], ["turnover", "Turnover", (v) => pct(v, 0)],
];

export default function Funds() {
  const [cat, setCat] = useState("");
  const list = useApi<any[]>(`/funds?category=${encodeURIComponent(cat)}`, [cat]);
  const [sel, setSel] = useState<string[]>([]);
  const [reports, setReports] = useState<any[]>([]);
  const [ov, setOv] = useState<any>(null);

  useEffect(() => {
    if (!sel.length) { setReports([]); setOv(null); return; }
    api("/funds/compare", { method: "POST", body: JSON.stringify({ codes: sel }) }).then(setReports);
    if (sel.length >= 2) api(`/funds/overlap/${sel[0]}/${sel[1]}`).then(setOv); else setOv(null);
  }, [sel]);
  useEffect(() => { if (list.data && !sel.length && list.data.length) setSel([list.data[0].scheme_code]); /* eslint-disable-next-line */ }, [list.data]);

  const synthetic = (list.data || []).some((f) => f.source_id?.startsWith("demo"));
  const cats = ["", "Index", "Large Cap", "Flexi Cap", "Small Cap", "Mid Cap", "ELSS", "Thematic", "Debt", "Liquid", "Hybrid"];
  const toggle = (c: string) => setSel(sel.includes(c) ? sel.filter((x) => x !== c) : [...sel, c].slice(-3));

  return (
    <div>
      <SyntheticBanner show={synthetic} />
      <PageHeader title="Mutual Funds" sub="Direct vs regular, rolling returns, risk-adjusted performance, costs, concentration and overlap. Primary sources: AMFI and AMC factsheets." />
      <div className="grid grid-cols-12 gap-3 p-6">
        <Panel className="col-span-4" title="Fund discovery" pad={false} right={<select value={cat} onChange={(e) => setCat(e.target.value)} className="!py-0.5 text-[11.5px]">{cats.map((c) => <option key={c} value={c}>{c || "All categories"}</option>)}</select>}>
          {list.loading ? <Loading /> : list.data?.length ? (
            <table className="tbl"><tbody>
              {list.data.map((f) => (
                <tr key={f.scheme_code} onClick={() => toggle(f.scheme_code)} className="cursor-pointer">
                  <td className="w-5"><input type="checkbox" readOnly checked={sel.includes(f.scheme_code)} /></td>
                  <td>{f.name}<div className="text-[11px] text-muted">{f.category} · {f.plan}{f.is_index && " · index"}</div></td>
                  <td className="r num text-[12px]">{pct(f.expense_ratio, 2)}</td>
                </tr>))}
            </tbody></table>
          ) : <Empty>No funds. Refresh AMFI on the Data Sources page.</Empty>}
          <p className="border-t border-line px-3 py-2 text-[11px] text-faint">Select up to 3 funds to compare. The first two are checked for overlap.</p>
        </Panel>

        <div className="col-span-8 space-y-3">
          {reports.length > 0 && (
            <Panel title="NAV vs benchmark (rebased)">
              <NavChart reports={reports} />
            </Panel>
          )}
          {reports.length > 0 && (
            <Panel title="Comparison" pad={false}>
              <table className="tbl">
                <thead><tr><th>Metric</th>{reports.map((r) => <th key={r.scheme_code} className="r">{r.name}</th>)}</tr></thead>
                <tbody>{ROWS.map(([k, l, f]) => <tr key={k}><td className="text-muted">{l}</td>{reports.map((r) => <td key={r.scheme_code} className="r num">{f(r[k])}</td>)}</tr>)}
                  <tr><td className="text-muted">Rolling 1Y (min / median / max)</td>{reports.map((r) => <td key={r.scheme_code} className="r num">{r.rolling_1y ? `${n(r.rolling_1y.min, 0)} / ${n(r.rolling_1y.median, 0)} / ${n(r.rolling_1y.max, 0)}%` : "—"}</td>)}</tr>
                  <tr><td className="text-muted">Data</td>{reports.map((r) => <td key={r.scheme_code} className="r"><FreshBadge f={r.source?.freshness} /></td>)}</tr>
                </tbody>
              </table>
            </Panel>
          )}
          <div className="grid grid-cols-2 gap-3">
            {reports.map((r) => (
              <Panel key={r.scheme_code} title={r.name}>
                <div className="label mb-1">Flags</div>
                {r.flags.length ? r.flags.map((f: string) => <div key={f} className="text-[12px] text-warn">⚠ {f}</div>) : <div className="text-[12px] text-muted">None.</div>}
                <div className="label mb-1 mt-3">Suitability (educational)</div>
                {r.suitability.map((s: string) => <div key={s} className="text-[12px]">· {s}</div>)}
                <div className="label mb-1 mt-3">Top holdings</div>
                {r.holdings.slice(0, 6).map((h: any) => <div key={h.symbol} className="flex justify-between text-[12px]"><span className="text-muted">{h.name}</span><span className="num">{n(h.weight * 100, 1)}%</span></div>)}
                <p className="mt-2 text-[11px] text-faint">{r.note}</p>
              </Panel>
            ))}
          </div>
          {ov && (
            <Panel title={`Portfolio overlap · ${n(ov.overlap_pct, 1)}%`}>
              {ov.common.length ? ov.common.map((c: any) => <div key={c.symbol} className="flex justify-between text-[12px]"><span className="num">{c.symbol}</span><span className="num text-muted">{n(c.weight_a * 100, 1)}% / {n(c.weight_b * 100, 1)}%</span></div>) : <div className="text-muted">No common itemised holdings.</div>}
              <p className="mt-2 text-[11px] text-faint">{ov.note}</p>
            </Panel>
          )}
          <Panel title="SIP calculator (illustrative)"><SipCalc /></Panel>
        </div>
      </div>
    </div>
  );
}

function NavChart({ reports }: { reports: any[] }) {
  const base = reports[0];
  if (!base?.nav_series) return <Empty>History not available. AMFI&apos;s free feed gives the latest NAV only. Backfill history with the worker.</Empty>;
  const data = base.nav_series.map((p: any, i: number) => {
    const row: any = { d: p.d };
    reports.forEach((r) => { const s = r.nav_series?.[i]; if (s) row[r.name] = (s.nav / r.nav_series[0].nav) * 100; });
    const b = base.benchmark_series?.[i];
    if (b) row["Benchmark"] = (b.v / base.benchmark_series[0].v) * 100;
    return row;
  });
  const keys = [...reports.map((r) => r.name), ...(base.benchmark_series ? ["Benchmark"] : [])];
  const colors = ["var(--chart-1)", "var(--chart-2)", "#9b7be0", "var(--chart-3)"];
  return (
    <ResponsiveContainer width="100%" height={240}>
      <LineChart data={data} margin={{ top: 6, right: 8, left: 0, bottom: 0 }}>
        <CartesianGrid stroke="var(--line)" vertical={false} />
        <XAxis dataKey="d" stroke="var(--faint)" fontSize={10.5} tickLine={false} axisLine={false} minTickGap={60} tickFormatter={(d) => d.slice(0, 7)} />
        <YAxis stroke="var(--faint)" fontSize={10.5} tickLine={false} axisLine={false} width={40} domain={["auto", "auto"]} />
        <Tooltip contentStyle={{ background: "var(--panel-solid)", border: "1px solid var(--line-strong)", fontSize: 12 }} formatter={(v: any) => n(v, 1)} />
        <Legend wrapperStyle={{ fontSize: 11 }} iconType="plainline" />
        {keys.map((k, i) => <Line key={k} dataKey={k} stroke={k === "Benchmark" ? "var(--chart-3)" : colors[i]} strokeDasharray={k === "Benchmark" ? "3 3" : undefined} dot={false} strokeWidth={1.3} isAnimationActive={false} />)}
      </LineChart>
    </ResponsiveContainer>
  );
}

function SipCalc() {
  const [amt, setAmt] = useState(10000), [yrs, setYrs] = useState(10), [r, setR] = useState(11);
  const m = r / 1200, k = yrs * 12;
  const fv = amt * ((Math.pow(1 + m, k) - 1) / m) * (1 + m);
  return (
    <div className="grid grid-cols-5 items-end gap-3">
      <label className="text-[11.5px] text-muted">Monthly SIP ₹<input type="number" value={amt} onChange={(e) => setAmt(+e.target.value)} className="mt-1 w-full" /></label>
      <label className="text-[11.5px] text-muted">Years<input type="number" value={yrs} onChange={(e) => setYrs(+e.target.value)} className="mt-1 w-full" /></label>
      <label className="text-[11.5px] text-muted">Assumed return %<input type="number" value={r} onChange={(e) => setR(+e.target.value)} className="mt-1 w-full" /></label>
      <Stat label="Invested" value={`₹${n(amt * k, 0)}`} />
      <Stat label="Value at assumed rate" value={`₹${n(fv, 0)}`} sub="An assumption, not a forecast" />
    </div>
  );
}
