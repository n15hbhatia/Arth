"use client";
import Link from "next/link";
import { Badge, Empty, ErrorBox, Loading, PageHeader, Panel } from "../../components/ui";
import { useApi } from "../../lib/api";
import { LABELS, n } from "../../lib/format";

export default function Radar() {
  const { data, error, loading } = useApi("/radar");
  if (loading) return <Loading what="Scanning for opportunities" />;
  if (error) return <ErrorBox error={error} />;
  return (
    <div>
      <PageHeader title="Opportunity Radar" sub={data.note} />
      <div className="grid grid-cols-2 gap-3 p-6">
        {Object.entries(data.presets).map(([k, p]: any) => (
          <Panel key={k} title={p.label} pad={false} right={<span className="num text-[11px] text-muted">{p.results.length} match(es)</span>}>
            <div className="border-b border-line px-3 py-1.5 text-[11px] text-faint">
              {p.filters.map((f: any) => `${LABELS[f.field] || f.field} ${f.op} ${f.value}`).join(" · ")}
            </div>
            {p.results.length ? (
              <table className="tbl">
                <tbody>
                  {p.results.map((r: any) => (
                    <tr key={r.symbol}>
                      <td><Link className="num text-accent" href={`/stock/${r.symbol}`}>{r.symbol}</Link><div className="text-[11.5px] text-muted">{r.name}</div></td>
                      <td className="text-[11.5px] text-muted">{r.sector}<div>{r.tailwinds?.slice(0, 2).join(" · ")}</div></td>
                      <td className="r num text-[12px]">ROCE {n(r.roce_avg_5, 0)}%<div className="text-muted">PEG {n(r.peg, 2)}</div></td>
                      <td className="r"><Badge kind={r.tier === "speculative" ? "warn" : "pos"}>{r.tier}</Badge></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : <Empty>No company passes every filter.</Empty>}
          </Panel>
        ))}
      </div>
      <p className="px-6 pb-6 text-[11.5px] text-faint">&quot;Speculative&quot; marks a company with high-severity red flags or implausibly fast recent growth. Open each company to see its bull, base and bear evidence, and ask the AI for catalysts and what would invalidate the thesis.</p>
    </div>
  );
}
