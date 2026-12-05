"use client";
import Link from "next/link";
import { use, useState } from "react";
import { Bars, Lines, PriceChart } from "../../../components/charts";
import { Badge, Button, ErrorBox, FreshBadge, Loading, PageHeader, Panel, ScoreBar, ScoreCell, SourceList, Stat, SyntheticBanner } from "../../../components/ui";
import { api, useApi } from "../../../lib/api";
import { inr, LABELS, n, pct } from "../../../lib/format";

const SECTIONS = ["Overview", "Financials", "Valuation", "Frameworks", "Risks", "Technicals", "Verdict", "Sources"];
const CAT_KIND: Record<string, string> = {
  "High-quality business at an attractive valuation": "pos", "High-quality business but expensive": "warn",
  "Emerging growth opportunity": "info", "Undervalued but financially risky": "warn", "Speculative opportunity": "neg",
  "Avoid or insufficient evidence": "neutral",
};

export default function StockPage({ params }: { params: Promise<{ symbol: string }> }) {
  const { symbol } = use(params);
  const { data: r, error, loading } = useApi(`/companies/${symbol}/report`, [symbol]);
  const [msg, setMsg] = useState<string | null>(null);
  if (loading) return <Loading what={`Building research report for ${symbol}`} />;
  if (error) return <ErrorBox error={error} />;
  const m = r.metrics, v = r.valuation, t = r.technicals, rt = r.ratings;
  const annual = r.financials.annual;
  const finChart = annual.map((a: any) => ({ x: a.year.replace("FY", "FY"), Sales: a.sales, "Operating profit": a.operating_profit, "Net profit": a.net_profit }));
  const retChart = annual.map((a: any, i: number) => ({ x: a.year, ROCE: m.roce_series?.[i], ROE: m.roe_series?.[i], OPM: m.opm_series?.[i] }));
  const cashChart = annual.map((a: any, i: number) => ({ x: a.year, "Net profit": a.net_profit, CFO: a.cfo, FCF: m.fcf_series?.[i] }));

  const act = async (fn: () => Promise<any>, ok: string) => { try { await fn(); setMsg(ok); } catch (e: any) { setMsg(e.message); } setTimeout(() => setMsg(null), 2500); };

  return (
    <div>
      <SyntheticBanner show={r.synthetic} />
      <PageHeader
        title={`${r.name}`}
        sub={<span className="flex items-center gap-2"><span className="num text-accent">{r.symbol}</span> · {r.exchange} · {r.sector} · {r.industry}</span>}
        right={<>
          {msg && <span className="text-[11.5px] text-muted">{msg}</span>}
          <Button onClick={() => act(() => api(`/watchlist/${r.symbol}`, { method: "POST" }), "Added to watchlist")}>+ Watchlist</Button>
          <Button onClick={() => act(() => api(`/library/report/${r.symbol}`, { method: "POST" }), "Saved to library")}>Save report</Button>
          <Link href={`/research?q=${encodeURIComponent(`Analyse ${r.symbol} and challenge the bull case`)}`}><Button kind="primary">Ask AI</Button></Link>
        </>}
      />
      <div className="sticky top-[45px] z-10 flex gap-0 border-b border-line bg-bg/95 px-6 backdrop-blur">
        {SECTIONS.map((s) => <a key={s} href={`#${s.toLowerCase()}`} className="border-b-2 border-transparent px-3 py-2 text-[12px] text-muted hover:border-accent hover:text-ink">{s}</a>)}
      </div>

      <div className="space-y-3 p-6">
        {/* Header strip */}
        <div className="grid grid-cols-12 gap-3">
          <Panel className="col-span-8">
            <div className="grid grid-cols-6 gap-4">
              <Stat label="Price" value={inr(m.price, 2)} sub={<span className="flex items-center gap-1"><FreshBadge f={m.price_freshness} /></span>} />
              <Stat label="Market cap" value={`₹${n(m.mcap_cr, 0)} cr`} sub={m.mcap_bucket} />
              <Stat label="P/E" value={n(m.pe, 1)} sub={m.earnings_basis} />
              <Stat label="ROCE 5y" value={pct(m.roce_avg_5)} />
              <Stat label="D/E" value={n(m.de, 2)} />
              <Stat label="Sales CAGR 5y" value={pct(m.rev_cagr_5)} />
            </div>
          </Panel>
          <Panel className="col-span-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="label">Research category</div>
                <div className="mt-1"><Badge kind={CAT_KIND[r.category]}>{r.category}</Badge></div>
              </div>
              <div className="text-right">
                <div className="label">Overall</div>
                <div className="num text-[22px] font-medium"><ScoreCell s={rt.overall} /><span className="text-[12px] text-faint">/10</span></div>
              </div>
            </div>
            <div className="mt-2 text-[11.5px] text-muted">Data confidence: <span className="text-ink">{r.confidence.level}</span>. {r.confidence.meaning}</div>
          </Panel>
        </div>

        {/* A. Overview */}
        <Panel title="A · Business overview" className="scroll-mt-24" >
          <div id="overview" className="grid grid-cols-3 gap-6">
            <div className="col-span-2 space-y-2 text-[13.5px] leading-relaxed">
              <p>{r.business.description || <span className="text-muted">{r.business.note}</span>}</p>
              {r.business.tailwinds?.length > 0 && <p><span className="label mr-2">Structural tailwinds</span>{r.business.tailwinds.join(" · ")}</p>}
              <p className="text-[12px] text-muted">How it makes money, who its customers are and how its competitive position holds up all need the latest annual report and investor presentation. Ask the AI to walk through them.</p>
            </div>
            <div className="space-y-2">
              <div className="label">Peers in dataset</div>
              <div className="flex flex-wrap gap-1.5">{r.peers.length ? r.peers.map((p: string) => <Link key={p} href={`/stock/${p}`}><Badge kind="accent">{p}</Badge></Link>) : <span className="text-muted">None loaded</span>}</div>
            </div>
          </div>
        </Panel>

        {/* B. Financials */}
        <div id="financials" className="grid scroll-mt-24 grid-cols-12 gap-3">
          <Panel className="col-span-6" title="B · Sales & profit (₹ cr)"><Bars data={finChart} bars={[{ key: "Sales", name: "Sales" }, { key: "Operating profit", name: "EBITDA" }, { key: "Net profit", name: "Net profit" }]} /></Panel>
          <Panel className="col-span-6" title="Returns & margins (%)"><Lines data={retChart} lines={[{ key: "ROCE", name: "ROCE" }, { key: "ROE", name: "ROE" }, { key: "OPM", name: "OPM" }]} unit="%" /></Panel>
          <Panel className="col-span-6" title="Earnings vs cash (₹ cr)"><Bars data={cashChart} bars={[{ key: "Net profit", name: "Net profit" }, { key: "CFO", name: "Operating cash flow" }, { key: "FCF", name: "Free cash flow" }]} /></Panel>
          <Panel className="col-span-6" title="Financial health">
            <div className="grid grid-cols-3 gap-4">
              <Stat label="Profit CAGR 5y" value={pct(m.profit_cagr_5)} sub={`10y ${pct(m.profit_cagr_10)}`} />
              <Stat label="EBITDA CAGR 5y" value={pct(m.ebitda_cagr_5)} />
              <Stat label="OPM latest" value={pct(m.opm_latest)} sub={`5y avg ${pct(m.opm_avg_5)}`} />
              <Stat label="Interest cover" value={m.interest_coverage ? `${n(m.interest_coverage, 1)}×` : "No debt cost"} />
              <Stat label="Cash conversion 5y" value={m.cash_conversion_5 != null ? `${n(m.cash_conversion_5 * 100, 0)}%` : "—"} sub="CFO ÷ net profit" />
              <Stat label="FCF positive" value={m.fcf_positive_ratio != null ? `${n(m.fcf_positive_ratio * 100, 0)}% of yrs` : "—"} />
              <Stat label="Promoter" value={pct(m.promoter_latest)} sub={m.promoter_change != null ? `${m.promoter_change > 0 ? "+" : ""}${n(m.promoter_change, 1)} pp · ${m.shareholding_period}` : ""} />
              <Stat label="Pledged" value={pct(m.pledged)} />
              <Stat label="Share count CAGR 5y" value={pct(m.share_cagr_5)} sub="dilution" />
            </div>
          </Panel>
          <Panel className="col-span-12" title={<span>Annual financials (₹ cr) · source <span className="num normal-case">{r.financials.source_id}</span></span>} pad={false}>
            <div className="overflow-x-auto">
              <table className="tbl">
                <thead><tr><th>Line item</th>{annual.map((a: any) => <th key={a.year} className="r">{a.year}</th>)}</tr></thead>
                <tbody>
                  {[["sales", "Sales"], ["operating_profit", "EBITDA"], ["depreciation", "Depreciation"], ["interest", "Interest"], ["net_profit", "Net profit"], ["cfo", "Operating cash flow"], ["capex", "Capex"], ["total_debt", "Borrowings"], ["equity", "Net worth"], ["cash", "Cash"]].map(([k, l]) => (
                    <tr key={k}><td className="text-muted">{l}</td>{annual.map((a: any) => <td key={a.year} className="r num">{n(a[k], 0)}</td>)}</tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>
        </div>

        {/* C. Valuation */}
        <div id="valuation" className="grid scroll-mt-24 grid-cols-12 gap-3">
          <Panel className="col-span-7" title="C · Intrinsic value estimates (₹ per share)" pad={false}>
            <table className="tbl">
              <thead><tr><th>Method</th><th className="r">Value</th><th className="r">vs price</th><th>Basis</th></tr></thead>
              <tbody>
                {v.methods.map((x: any) => (
                  <tr key={x.method}><td>{x.method}</td><td className="r num">{n(x.value, 0)}</td>
                    <td className={`r num ${x.value > m.price ? "text-pos" : "text-neg"}`}>{m.price ? `${n((x.value / m.price - 1) * 100, 0)}%` : "—"}</td>
                    <td className="text-[12px] text-muted">{x.detail}</td></tr>
                ))}
              </tbody>
            </table>
            {v.intrinsic_base && <RangeBar low={v.intrinsic_low} base={v.intrinsic_base} high={v.intrinsic_high} price={m.price} />}
            <div className="space-y-1 px-3 pb-3">
              {v.warnings.map((w: string) => <div key={w} className="text-[12px] text-warn">⚠ {w}</div>)}
            </div>
          </Panel>
          <Panel className="col-span-5" title="Multiples & assumptions">
            <div className="grid grid-cols-3 gap-4">
              {["pe", "pb", "ev_ebitda", "peg", "ps", "fcf_yield"].map((k) => <Stat key={k} label={LABELS[k] || k} value={n(m[k], 2)} />)}
              <Stat label="Hist. P/E median" value={n(m.pe_hist_median, 1)} sub={m.pe_hist_min ? `range ${n(m.pe_hist_min, 0)}–${n(m.pe_hist_max, 0)}` : undefined} />
              <Stat label="Margin of safety" value={pct(v.margin_of_safety_pct)} sub="vs central estimate" />
              <Stat label="Implied FCF growth" value={pct(v.reverse_dcf_implied_growth_pct)} sub="reverse DCF, 10y" />
            </div>
            <div className="mt-4 border-t border-line pt-3 text-[12px] text-muted">
              <div className="label mb-1">Labelled assumptions</div>
              {Object.entries(v.assumptions || {}).map(([k, x]) => <div key={k} className="flex justify-between"><span>{k.replace(/_/g, " ")}</span><span className="num text-ink">{String(x)}</span></div>)}
              <p className="mt-2">A low P/E doesn&apos;t mean undervalued on its own. Compare against growth (PEG), history and cash generation.</p>
            </div>
          </Panel>
        </div>

        {/* D. Frameworks */}
        <Panel title="D · Investor framework analysis" pad={false}>
          <div id="frameworks" className="scroll-mt-24" />
          <table className="tbl">
            <thead><tr><th className="w-[170px]">Investor</th><th className="w-[230px]">Lens</th><th className="r w-[60px]">Score</th><th>Reasoning</th></tr></thead>
            <tbody>
              {r.frameworks.map((f: any) => <FrameworkRow key={f.investor} f={f} />)}
            </tbody>
          </table>
          {r.framework_conflicts.length > 0 && (
            <div className="border-t border-line p-3">
              <div className="label mb-1">Where the frameworks disagree</div>
              {r.framework_conflicts.map((c: string) => <div key={c} className="text-[12.5px]">↔ {c}</div>)}
            </div>
          )}
          <p className="border-t border-line p-3 text-[11.5px] text-faint">These are Arth&apos;s transparent rule sets, inspired by each investor&apos;s published philosophy. They aren&apos;t the investors&apos; own models. N/A means the framework doesn&apos;t fit or its inputs are missing.</p>
        </Panel>

        {/* E. Risks */}
        <Panel title={`E · Risk assessment · ${r.red_flags.length} flag(s)`} pad={false}>
          <div id="risks" className="scroll-mt-24" />
          {r.red_flags.length ? (
            <table className="tbl"><thead><tr><th className="w-[80px]">Severity</th><th className="w-[140px]">Category</th><th className="w-[260px]">Flag</th><th>Evidence</th></tr></thead>
              <tbody>{r.red_flags.map((f: any, i: number) => (
                <tr key={i}><td><Badge kind={f.severity === "high" ? "neg" : f.severity === "medium" ? "warn" : "neutral"}>{f.severity}</Badge></td><td className="text-muted">{f.category}</td><td>{f.title}</td><td className="text-muted">{f.evidence}</td></tr>
              ))}</tbody></table>
          ) : <div className="p-3 text-muted">No quantitative red flags detected. Qualitative risks (regulation, disruption, customer concentration) still need a reading of the filings.</div>}
        </Panel>

        {/* Technicals */}
        <div id="technicals" className="grid scroll-mt-24 grid-cols-12 gap-3">
          <Panel className="col-span-8" title={<span className="flex items-center gap-2">Price · 50/200 DMA <FreshBadge f={m.price_freshness} /></span>}>
            {r.price_series?.length ? <PriceChart data={r.price_series} /> : <div className="text-muted">No price history available.</div>}
          </Panel>
          <Panel className="col-span-4" title="Technical signals (short-term mode)">
            {t.available ? (
              <div className="space-y-3">
                <div className="grid grid-cols-3 gap-3">
                  <Stat label="Trend" value={t.trend} />
                  <Stat label="RSI 14" value={n(t.rsi14, 0)} />
                  <Stat label="MACD hist" value={n(t.macd_hist, 2)} />
                  <Stat label="Mom 12-1" value={pct(t.momentum_12_1_pct)} />
                  <Stat label="RS vs index 3m" value={pct(t.relative_strength_3m_pct)} />
                  <Stat label="Volatility" value={pct(t.volatility_ann_pct, 0)} />
                </div>
                {t.setup_allowed && t.setup ? (
                  <div className="border border-line p-2 text-[12.5px]">
                    <div className="label mb-1">{t.setup.type}</div>
                    <div className="num">Entry ₹{n(t.setup.entry_zone[0], 2)}–{n(t.setup.entry_zone[1], 2)} · Stop ₹{n(t.setup.stop_loss, 2)}</div>
                    <div className="num">Targets {t.setup.targets.map((x: number) => `₹${n(x, 2)}`).join(", ")} · R/R {n(t.setup.risk_reward, 2)}</div>
                    {t.setup.notes.map((x: string) => <div key={x} className="text-muted">· {x}</div>)}
                    <div className="mt-1 text-warn">Invalidation: {t.setup.invalidation}</div>
                    <div className="mt-1 text-[11px] text-faint">{t.setup.disclaimer}</div>
                  </div>
                ) : (
                  <div className="border border-warn/40 bg-warn/5 p-2 text-[12px] text-warn">No trade levels: {t.setup_block_reason}</div>
                )}
                <p className="text-[11px] text-faint">Technical signals describe price behaviour. They aren&apos;t a view on business value.</p>
              </div>
            ) : <div className="text-muted">{t.reason || "Technicals unavailable."}</div>}
          </Panel>
        </div>

        {/* F. Verdict */}
        <Panel title="F · Research verdict">
          <div id="verdict" className="grid scroll-mt-24 grid-cols-12 gap-6">
            <div className="col-span-4 space-y-3">
              <ScoreBar label="Business quality" value={rt.business_quality} />
              <ScoreBar label="Financial health" value={rt.financial_health} note={rt.notes?.financial_health} />
              <ScoreBar label="Growth potential" value={rt.growth} />
              <ScoreBar label="Valuation" value={rt.valuation} />
              <ScoreBar label="Risk (higher = riskier)" value={rt.risk} invert />
              <ScoreBar label="Overall research score" value={rt.overall} />
            </div>
            <div className="col-span-4 space-y-2">
              <Badge kind={CAT_KIND[r.category]}>{r.category}</Badge>
              <p className="text-[13px]">{r.category_reason}</p>
              <div className="label mt-3">Confidence: {r.confidence.level}</div>
              <ul className="list-disc pl-4 text-[12px] text-muted">{r.confidence.reasons.map((x: string) => <li key={x}>{x}</li>)}</ul>
            </div>
            <div className="col-span-4 space-y-3 text-[12.5px]">
              <div><div className="label mb-1 !text-pos">What would strengthen the thesis</div><ul className="list-disc space-y-0.5 pl-4">{r.thesis.strengthen.map((x: string) => <li key={x}>{x}</li>)}</ul></div>
              <div><div className="label mb-1 !text-neg">What would invalidate it</div><ul className="list-disc space-y-0.5 pl-4">{r.thesis.invalidate.map((x: string) => <li key={x}>{x}</li>)}</ul></div>
            </div>
          </div>
        </Panel>

        <Panel title="Sources & audit trail" pad={false}>
          <div id="sources" className="scroll-mt-24" />
          <SourceList sources={r.sources} />
        </Panel>
        <p className="px-1 text-[11.5px] text-faint">{r.disclosure}</p>
      </div>
    </div>
  );
}

function FrameworkRow({ f }: { f: any }) {
  const [open, setOpen] = useState(false);
  return (
    <tr className="cursor-pointer" onClick={() => setOpen(!open)}>
      <td className="font-medium">{f.investor}</td>
      <td className="text-[12px] text-muted">{f.lens}</td>
      <td className="r text-[14px]"><ScoreCell s={f.score} /></td>
      <td className="text-[12px]">
        {f.score === null && <div className="text-muted">{f.na_reason}</div>}
        {Object.keys(f.sub_scores || {}).length > 0 && (
          <div className="mb-1 flex gap-3">{Object.entries(f.sub_scores).map(([k, x]: any) => <span key={k}><span className="label">{k}</span> <ScoreCell s={x} /></span>)}</div>
        )}
        {(open ? f.reasons : f.reasons.slice(0, 2)).map((x: string, i: number) => (
          <div key={i} className={x.startsWith("✓") ? "text-ink" : x.startsWith("✗") ? "text-muted" : "text-faint"}>{x}</div>
        ))}
        {f.reasons.length > 2 && <div className="text-[11px] text-accent">{open ? "Show less" : `+${f.reasons.length - 2} more`}</div>}
        {open && f.caveat && <div className="mt-1 text-[11.5px] text-warn">Caveat: {f.caveat}</div>}
      </td>
    </tr>
  );
}

function RangeBar({ low, base, high, price }: { low: number; base: number; high: number; price: number }) {
  const lo = Math.min(low, price) * 0.9, hi = Math.max(high, price) * 1.05;
  const pos = (x: number) => `${((x - lo) / (hi - lo)) * 100}%`;
  return (
    <div className="px-3 py-4">
      <div className="label mb-5">Intrinsic range vs price</div>
      <div className="relative h-[6px] bg-panel2">
        <div className="absolute h-full bg-accent/30" style={{ left: pos(low), width: `calc(${pos(high)} - ${pos(low)})` }} />
        <div className="absolute -top-1 h-[14px] w-[2px] bg-accent" style={{ left: pos(base) }} />
        <div className="absolute -top-2 h-[22px] w-[2px] bg-ink" style={{ left: pos(price) }} />
        <div className="num absolute -top-5 -translate-x-1/2 text-[11px]" style={{ left: pos(price) }}>Price ₹{n(price, 0)}</div>
        <div className="num absolute top-3 -translate-x-1/2 text-[11px] text-accent" style={{ left: pos(base) }}>Central ₹{n(base, 0)}</div>
      </div>
      <div className="num mt-6 flex justify-between text-[11px] text-muted"><span>Low ₹{n(low, 0)}</span><span>High ₹{n(high, 0)}</span></div>
    </div>
  );
}
