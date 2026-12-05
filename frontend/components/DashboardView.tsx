"use client";
import Link from "next/link";
import { AreaSpark, HBar } from "../components/charts";
import { Badge, Empty, ErrorBox, FreshBadge, Loading, PageHeader, Panel, Stat, SyntheticBanner } from "../components/ui";
import { useApi } from "../lib/api";
import { inr, n, pct, signed, tone } from "../lib/format";

function macroImplications(m: any): { fact: string; read: string }[] {
  if (!m) return [];
  const out = [];
  if (m.repo_trend === "easing")
    out.push({ fact: `Repo rate ${m.repo_rate}%, policy easing`, read: "Lower borrowing costs help lenders' credit growth, autos, real estate and leveraged capex companies, but can squeeze bank margins (NIM) at first." });
  if (m.repo_trend === "tightening")
    out.push({ fact: `Repo rate ${m.repo_rate}%, policy tightening`, read: "Higher rates pressure leveraged companies and long-duration growth valuations. Floating-rate debt funds benefit." });
  if (m.cpi != null)
    out.push({ fact: `CPI inflation ${m.cpi}%`, read: m.cpi < 4 ? "Inflation below the RBI's 4% target gives room for policy support and eases input costs for consumer companies." : "Inflation above target limits rate cuts and pressures consumer-staples margins." });
  if (m.usd_inr != null)
    out.push({ fact: `USD/INR ${m.usd_inr}`, read: "A weaker rupee raises exporters' INR revenue (IT, pharma, specialty chemicals) and raises costs for importers (oil marketers, electronics assemblers)." });
  if (m.fii_flow_month_cr != null)
    out.push({ fact: `FII flow ₹${n(m.fii_flow_month_cr, 0)} cr, DII ₹${n(m.dii_flow_month_cr, 0)} cr (month)`, read: m.fii_flow_month_cr < 0 && m.dii_flow_month_cr > 0 ? "Domestic flows (SIPs) are absorbing foreign selling. Large caps that FIIs own heavily may lag while that lasts." : "Check which segment the flows are concentrated in." });
  return out;
}

export default function DashboardView() {
  const mk = useApi("/market/overview");
  const pf = useApi("/portfolio/analysis");
  const wl = useApi<any[]>("/watchlist");
  if (mk.loading) return <Loading what="Loading market overview" />;
  if (mk.error) return <ErrorBox error={`Backend unreachable: ${mk.error}. Start the API (see README).`} />;
  const d = mk.data;
  const synthetic = d.index?.source?.freshness === "synthetic";
  const alerts = (wl.data || []).flatMap((w: any) => (w.alerts || []).map((a: string) => ({ symbol: w.symbol, a })));

  return (
    <div>
      <SyntheticBanner show={synthetic} />
      <PageHeader title="Dashboard" sub="Indian market overview, your portfolio and research alerts" />
      <div className="grid grid-cols-12 gap-3 p-6">
        <Panel className="col-span-8" title={<span className="flex items-center gap-2">{d.index.name} <FreshBadge f={d.index.source?.freshness} /></span>}
          right={<span className="text-[11px] text-muted">{d.live ? "Live" : "Not live: needs a licensed feed"}</span>}>
          <div className="mb-2 flex items-baseline gap-4">
            <span className="num text-[22px] font-medium">{n(d.index.last, 2)}</span>
            <span className={`num ${tone(d.index.change_1d)}`}>{signed(d.index.change_1d)}%</span>
            <span className="text-[11.5px] text-muted">1 year · daily close</span>
          </div>
          <AreaSpark data={d.index.series} height={190} />
        </Panel>

        <Panel className="col-span-4" title="Macro snapshot" right={d.macro_source && <FreshBadge f={d.macro_source.freshness} />}>
          {d.macro ? (
            <div className="grid grid-cols-2 gap-x-4 gap-y-3">
              <Stat label="Repo rate" value={pct(d.macro.repo_rate, 2)} sub={d.macro.repo_trend} />
              <Stat label="CPI inflation" value={pct(d.macro.cpi)} />
              <Stat label="GDP growth" value={pct(d.macro.gdp_growth)} />
              <Stat label="USD/INR" value={n(d.macro.usd_inr, 2)} />
              <Stat label="Brent ($)" value={n(d.macro.brent, 1)} />
              <Stat label="FII / DII (₹ cr)" value={<span><span className={tone(d.macro.fii_flow_month_cr)}>{n(d.macro.fii_flow_month_cr, 0)}</span> / <span className={tone(d.macro.dii_flow_month_cr)}>{n(d.macro.dii_flow_month_cr, 0)}</span></span>} />
            </div>
          ) : <Empty>No macro source connected.</Empty>}
          {d.macro_source && <div className="mt-3 text-[11px] text-muted">Source: {d.macro_source.label}</div>}
        </Panel>

        <Panel className="col-span-4" title="Top gainers · 1D" pad={false}>
          <MoverTable rows={d.gainers} />
        </Panel>
        <Panel className="col-span-4" title="Top losers · 1D" pad={false}>
          <MoverTable rows={d.losers} />
        </Panel>
        <Panel className="col-span-4" title="Sector performance · 1W avg %">
          <HBar items={d.sectors.map((s: any) => ({ label: s.sector, value: s.change_1w }))} />
        </Panel>

        <Panel className="col-span-4" title="Portfolio snapshot" right={<Link href="/portfolio" className="text-[11px] text-accent">Open →</Link>}>
          {pf.data && !pf.data.empty ? (
            <div className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <Stat label="Value" value={inr(pf.data.total_value)} />
                <Stat label="Unrealised" value={<span className={tone(pf.data.total_value - pf.data.total_cost)}>{inr(pf.data.total_value - pf.data.total_cost)}</span>} />
                <Stat label="Effective positions" value={n(pf.data.concentration.effective_positions, 1)} />
                <Stat label="Largest" value={`${n(pf.data.concentration.top_weight, 1)}%`} sub={pf.data.concentration.top_position} />
              </div>
              {pf.data.flags.slice(0, 2).map((f: string) => <div key={f} className="text-[12px] text-warn">⚠ {f}</div>)}
            </div>
          ) : <Empty>No holdings yet. <Link className="text-accent" href="/portfolio">Add holdings</Link></Empty>}
        </Panel>

        <Panel className="col-span-4" title="Watchlist" pad={false} right={<Link href="/watchlist" className="text-[11px] text-accent">Open →</Link>}>
          {wl.data?.length ? (
            <table className="tbl"><tbody>
              {wl.data.slice(0, 6).map((w: any) => (
                <tr key={w.symbol}>
                  <td><Link className="num text-accent" href={`/stock/${w.symbol}`}>{w.symbol}</Link></td>
                  <td className="r num">{inr(w.metrics?.price, 2)}</td>
                  <td className={`r num ${tone(w.changes?.price?.pct)}`}>{w.changes?.price ? `${signed(w.changes.price.pct)}%` : "—"}</td>
                </tr>))}
            </tbody></table>
          ) : <Empty>Nothing tracked yet.</Empty>}
        </Panel>

        <Panel className="col-span-4" title="Research alerts">
          {alerts.length ? alerts.map((x: any, i: number) => (
            <div key={i} className="border-b border-line py-1.5 text-[12.5px] last:border-0"><Link className="num text-accent" href={`/stock/${x.symbol}`}>{x.symbol}</Link> {x.a}</div>
          )) : <Empty>No alerts. Alerts fire when a watched company's fundamentals or pledge change.</Empty>}
        </Panel>

        <Panel className="col-span-12" title="Market intelligence: what the macro data could mean"
          right={<Badge kind="warn">No news feed connected</Badge>}>
          <table className="tbl">
            <thead><tr><th className="w-[280px]">Verified data point</th><th>Arth&apos;s interpretation (analysis, not fact)</th></tr></thead>
            <tbody>{macroImplications(d.macro).map((r) => <tr key={r.fact}><td className="num">{r.fact}</td><td className="text-muted">{r.read}</td></tr>)}</tbody>
          </table>
          <p className="mt-2 text-[11.5px] text-faint">Connect RBI, SEBI, exchange-filing and news adapters to monitor policy changes, results and corporate actions. Ask the AI Research page how a development affects a specific company.</p>
        </Panel>
      </div>
    </div>
  );
}

function MoverTable({ rows }: { rows: any[] }) {
  return (
    <table className="tbl">
      <tbody>
        {rows.map((r) => (
          <tr key={r.symbol}>
            <td><Link className="num text-accent" href={`/stock/${r.symbol}`}>{r.symbol}</Link></td>
            <td className="r num">{n(r.price, 2)}</td>
            <td className={`r num ${tone(r.change_1d)}`}>{signed(r.change_1d)}%</td>
            <td className={`r num text-[11px] ${tone(r.change_1w)}`}>{signed(r.change_1w, 1)}% 1W</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
