"use client";
import Link from "next/link";
import { useState } from "react";
import { Badge, Button, Empty, Loading, PageHeader, Panel } from "../../components/ui";
import { api, useApi } from "../../lib/api";
import { LABELS, n, signed, tone } from "../../lib/format";

const K = ["price", "pe", "peg", "roce_latest", "opm_latest", "de", "promoter_latest", "pledged"];

export default function Watchlist() {
  const w = useApi<any[]>("/watchlist");
  const [sym, setSym] = useState("");
  const add = async () => { if (!sym) return; await api(`/watchlist/${sym.toUpperCase()}`, { method: "POST" }).catch((e) => alertless(e)); setSym(""); w.reload(); };
  const del = async (s: string) => { await api(`/watchlist/${s}`, { method: "DELETE" }); w.reload(); };
  return (
    <div>
      <PageHeader title="Watchlist" sub="Tracks valuation and fundamental changes since you added each company, plus alerts on pledges, ROCE and re-rating"
        right={<><input value={sym} onChange={(e) => setSym(e.target.value)} placeholder="Symbol" className="w-[140px]" onKeyDown={(e) => e.key === "Enter" && add()} /><Button kind="primary" onClick={add}>Track</Button></>} />
      <div className="p-6">
        <Panel pad={false}>
          {w.loading ? <Loading /> : w.data?.length ? (
            <div className="overflow-x-auto">
              <table className="tbl">
                <thead><tr><th>Company</th>{K.map((k) => <th key={k} className="r">{LABELS[k] || k}</th>)}<th>Latest quarter</th><th>Alerts</th><th /></tr></thead>
                <tbody>
                  {w.data.map((x) => x.missing ? <tr key={x.symbol}><td colSpan={12} className="text-muted">{x.symbol}: data no longer available</td></tr> : (
                    <tr key={x.symbol}>
                      <td><Link className="num text-accent" href={`/stock/${x.symbol}`}>{x.symbol}</Link> {x.synthetic && <Badge kind="neg">demo</Badge>}<div className="text-[11.5px] text-muted">{x.name}</div></td>
                      {K.map((k) => (
                        <td key={k} className="r num">{n(x.metrics[k], k === "price" ? 2 : 1)}
                          {x.changes[k] && <div className={`text-[10.5px] ${tone(x.changes[k].pct)}`}>{signed(x.changes[k].pct, 1)}%</div>}
                        </td>
                      ))}
                      <td className="text-[11.5px] text-muted">{x.latest_quarter ? `${x.latest_quarter.period}: sales ₹${n(x.latest_quarter.sales, 0)} cr, PAT ₹${n(x.latest_quarter.net_profit, 0)} cr` : "—"}</td>
                      <td className="text-[11.5px]">{x.alerts.length ? x.alerts.map((a: string) => <div key={a} className="text-warn">⚠ {a}</div>) : <span className="text-muted">—</span>}</td>
                      <td><Button kind="ghost" onClick={() => del(x.symbol)}>×</Button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : <Empty>No tracked companies. Add a symbol above or use “+ Watchlist” on a stock report.</Empty>}
        </Panel>
        <p className="mt-2 text-[11.5px] text-faint">Percent changes are measured from the snapshot taken when each company was added. The worker re-checks alerts after market close.</p>
      </div>
    </div>
  );
}

function alertless(e: any) { console.warn(e); }
