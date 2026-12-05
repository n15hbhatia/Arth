"use client";
import Link from "next/link";
import { useState } from "react";
import { HBar } from "../../components/charts";
import { Badge, Button, Empty, ErrorBox, Loading, PageHeader, Panel, Stat, SyntheticBanner } from "../../components/ui";
import { api, useApi } from "../../lib/api";
import { inr, n, pct, signed, tone } from "../../lib/format";

export default function Portfolio() {
  const a = useApi("/portfolio/analysis");
  const [form, setForm] = useState({ kind: "stock", identifier: "", qty: "", avg_cost: "" });
  const [err, setErr] = useState<string | null>(null);

  const add = async () => {
    setErr(null);
    try {
      await api("/portfolio/holdings", { method: "POST", body: JSON.stringify({ ...form, qty: +form.qty, avg_cost: +form.avg_cost }) });
      setForm({ ...form, identifier: "", qty: "", avg_cost: "" });
      a.reload();
    } catch (e: any) { setErr(e.message); }
  };
  const del = async (id: number) => { await api(`/portfolio/holdings/${id}`, { method: "DELETE" }); a.reload(); };
  const d = a.data;

  return (
    <div>
      <SyntheticBanner show={!!d?.synthetic} />
      <PageHeader title="Portfolio" sub="Diversification, concentration, look-through exposure via funds, risk, and whether a fall is volatility or a broken thesis" />
      <div className="grid grid-cols-12 gap-3 p-6">
        <Panel className="col-span-12" title="Add holding">
          <div className="flex flex-wrap items-end gap-2">
            <select value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })}><option value="stock">Stock</option><option value="fund">Mutual fund</option></select>
            <input placeholder={form.kind === "stock" ? "Symbol, e.g. DEMOCONS" : "Scheme code, e.g. DEMO-MF-002"} value={form.identifier} onChange={(e) => setForm({ ...form, identifier: e.target.value })} className="w-[240px]" />
            <input placeholder={form.kind === "stock" ? "Quantity" : "Units"} value={form.qty} onChange={(e) => setForm({ ...form, qty: e.target.value })} className="w-[110px]" />
            <input placeholder="Avg cost ₹" value={form.avg_cost} onChange={(e) => setForm({ ...form, avg_cost: e.target.value })} className="w-[110px]" />
            <Button kind="primary" onClick={add}>Add</Button>
            {err && <span className="text-neg">{err}</span>}
          </div>
        </Panel>

        {a.loading ? <div className="col-span-12"><Loading /></div> : a.error ? <div className="col-span-12"><ErrorBox error={a.error} /></div> : d?.empty ? (
          <div className="col-span-12"><Empty>No holdings yet. Add your stocks and funds above.</Empty></div>
        ) : d && (<>
          <Panel className="col-span-12">
            <div className="grid grid-cols-6 gap-4">
              <Stat label="Value" value={inr(d.total_value)} />
              <Stat label="Cost" value={inr(d.total_cost)} />
              <Stat label="Unrealised" value={<span className={tone(d.total_value - d.total_cost)}>{inr(d.total_value - d.total_cost)}</span>} sub={pct((d.total_value / d.total_cost - 1) * 100)} />
              <Stat label="Effective positions" value={n(d.concentration.effective_positions, 1)} sub={`HHI ${n(d.concentration.hhi, 3)}`} />
              <Stat label="Volatility (1Y)" value={pct(d.risk?.volatility_ann_pct)} />
              <Stat label="1Y return vs index" value={<span><span className={tone(d.risk?.return_1y_pct)}>{pct(d.risk?.return_1y_pct)}</span> <span className="text-muted">/ {pct(d.risk?.benchmark_return_1y_pct)}</span></span>} sub="current weights, backward-looking" />
            </div>
          </Panel>

          <Panel className="col-span-12" title="Holdings" pad={false}>
            <table className="tbl">
              <thead><tr><th>Holding</th><th>Type</th><th className="r">Qty</th><th className="r">Avg cost</th><th className="r">Price/NAV</th><th className="r">Value</th><th className="r">Weight</th><th className="r">P&amp;L</th><th>Thesis check</th><th /></tr></thead>
              <tbody>
                {d.holdings.map((h: any) => (
                  <tr key={h.id}>
                    <td>{h.kind === "stock" ? <Link className="num text-accent" href={`/stock/${h.identifier}`}>{h.identifier}</Link> : <span className="num">{h.identifier}</span>}<div className="text-[11.5px] text-muted">{h.name}</div></td>
                    <td className="text-muted">{h.sector || h.category}</td>
                    <td className="r num">{n(h.qty, 0)}</td><td className="r num">{n(h.avg_cost, 2)}</td><td className="r num">{n(h.price, 2)}</td>
                    <td className="r num">{n(h.value, 0)}</td><td className="r num">{n(h.weight, 1)}%</td>
                    <td className={`r num ${tone(h.unrealised)}`}>{signed(h.unrealised_pct, 1)}%</td>
                    <td className="max-w-[280px] text-[11.5px]">{h.thesis_check ? <><Badge kind={h.thesis_check.status === "review" ? "warn" : h.thesis_check.status === "price_only" ? "info" : "pos"}>{h.thesis_check.status.replace("_", " ")}</Badge> <span className="text-muted">{h.thesis_check.detail}</span></> : "—"}</td>
                    <td><Button kind="ghost" onClick={() => del(h.id)}>×</Button></td>
                  </tr>
                ))}
              </tbody>
            </table>
            {d.missing?.length > 0 && <div className="p-3 text-[12px] text-warn">No data for: {d.missing.join(", ")}</div>}
          </Panel>

          <Panel className="col-span-4" title="Sector exposure % (incl. via funds)"><HBar items={Object.entries(d.allocation.sector).map(([k, v]: any) => ({ label: k, value: v }))} /></Panel>
          <Panel className="col-span-4" title="Market-cap exposure %"><HBar items={Object.entries(d.allocation.mcap).map(([k, v]: any) => ({ label: k, value: v }))} /></Panel>
          <Panel className="col-span-4" title="Asset allocation %"><HBar items={Object.entries(d.allocation.asset).map(([k, v]: any) => ({ label: k, value: v }))} /></Panel>

          <Panel className="col-span-6" title="Issues found">
            {d.flags.length ? d.flags.map((f: string) => <div key={f} className="border-b border-line py-1.5 text-[12.5px] text-warn last:border-0">⚠ {f}</div>) : <div className="text-muted">No concentration or overlap issues found.</div>}
          </Panel>
          <Panel className="col-span-6" title="Construction suggestions">
            {d.suggestions.map((s: string) => <div key={s} className="border-b border-line py-1.5 text-[12.5px] last:border-0">→ {s}</div>)}
            <p className="mt-2 text-[11px] text-faint">Arth won&apos;t suggest selling a business because its price fell. The thesis check separates price moves from deteriorating fundamentals.</p>
          </Panel>

          {d.risk?.correlation && (
            <Panel className="col-span-12" title="Correlation (1Y daily returns)" pad={false}>
              <div className="overflow-x-auto p-3">
                <table className="num text-[11px]">
                  <thead><tr><th /> {d.risk.correlation.labels.map((l: string) => <th key={l} className="px-2 py-1 font-normal text-muted">{l}</th>)}</tr></thead>
                  <tbody>{d.risk.correlation.matrix.map((row: number[], i: number) => (
                    <tr key={i}><td className="pr-2 text-muted">{d.risk.correlation.labels[i]}</td>
                      {row.map((v, j) => <td key={j} className="px-2 py-1 text-center" style={{ background: `color-mix(in srgb, var(--accent) ${Math.max(0, v) * 60}%, transparent)` }}>{n(v, 2)}</td>)}</tr>
                  ))}</tbody>
                </table>
                <p className="mt-2 text-faint">{d.risk.note}</p>
              </div>
            </Panel>
          )}
          <p className="col-span-12 text-[11.5px] text-faint">{d.disclosure}</p>
        </>)}
      </div>
    </div>
  );
}
