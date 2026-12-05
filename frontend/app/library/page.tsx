"use client";
import Link from "next/link";
import { useState } from "react";
import { Badge, Button, Empty, Loading, PageHeader, Panel } from "../../components/ui";
import { api, useApi } from "../../lib/api";
import { fmtDate } from "../../lib/format";

export default function Library() {
  const [kind, setKind] = useState("");
  const lib = useApi<any[]>(`/library${kind ? `?kind=${kind}` : ""}`, [kind]);
  const [f, setF] = useState({ kind: "thesis", symbol: "", title: "", body: "" });
  const [open, setOpen] = useState<number | null>(null);
  const save = async () => {
    if (!f.title) return;
    await api("/library", { method: "POST", body: JSON.stringify({ ...f, symbol: f.symbol.toUpperCase() || null }) });
    setF({ ...f, title: "", body: "" });
    lib.reload();
  };
  const del = async (id: number) => { await api(`/library/${id}`, { method: "DELETE" }); lib.reload(); };

  return (
    <div>
      <PageHeader title="Research Library" sub="Saved theses, report snapshots and personal notes. A record of what you believed, and why, at the time." />
      <div className="grid grid-cols-12 gap-3 p-6">
        <Panel className="col-span-4" title="New entry">
          <div className="space-y-2">
            <div className="flex gap-2">
              <select value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })}><option value="thesis">Investment thesis</option><option value="note">Note</option></select>
              <input placeholder="Symbol (optional)" value={f.symbol} onChange={(e) => setF({ ...f, symbol: e.target.value })} className="flex-1" />
            </div>
            <input placeholder="Title" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} className="w-full" />
            <textarea rows={10} value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} className="w-full"
              placeholder={"Thesis: why this business wins…\nWhat must go right:\nWhat would make me sell (invalidation):\nEntry valuation considerations:\nMilestones to monitor:"} />
            <Button kind="primary" onClick={save}>Save</Button>
            <p className="text-[11px] text-faint">Tip: ask the AI Research page to “challenge my thesis on …” and paste your thesis.</p>
          </div>
        </Panel>
        <Panel className="col-span-8" pad={false} title="Entries" right={<select value={kind} onChange={(e) => setKind(e.target.value)} className="!py-0.5 text-[11.5px]"><option value="">All</option><option value="thesis">Theses</option><option value="report">Reports</option><option value="note">Notes</option></select>}>
          {lib.loading ? <Loading /> : lib.data?.length ? lib.data.map((x) => (
            <div key={x.id} className="border-b border-line px-3 py-2.5 last:border-0">
              <div className="flex items-center gap-2">
                <Badge kind={x.kind === "thesis" ? "accent" : x.kind === "report" ? "info" : "neutral"}>{x.kind}</Badge>
                {x.symbol && <Link href={`/stock/${x.symbol}`} className="num text-accent">{x.symbol}</Link>}
                <button onClick={() => setOpen(open === x.id ? null : x.id)} className="font-medium hover:text-accent">{x.title}</button>
                <span className="ml-auto num text-[11px] text-faint">{fmtDate(x.created_at)}</span>
                <Button kind="ghost" onClick={() => del(x.id)}>×</Button>
              </div>
              <div className={`mt-1 whitespace-pre-wrap text-[12.5px] text-muted ${open === x.id ? "" : "line-clamp-2"}`}>{x.body}</div>
              {open === x.id && x.payload?.report && (
                <div className="mt-2 text-[12px] text-muted">Snapshot: overall {x.payload.report.ratings.overall}/10 · confidence {x.payload.report.confidence.level} · price ₹{x.payload.report.metrics.price}. <Link className="text-accent" href={`/stock/${x.symbol}`}>Compare with today →</Link></div>
              )}
            </div>
          )) : <Empty>Nothing saved yet.</Empty>}
        </Panel>
      </div>
    </div>
  );
}
