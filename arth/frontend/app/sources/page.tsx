"use client";
import { useState } from "react";
import { Badge, Button, Loading, PageHeader, Panel } from "../../components/ui";
import { api, useApi } from "../../lib/api";

export default function Sources() {
  const s = useApi("/sources");
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const upload = async (e: React.FormEvent<HTMLFormElement>, path: string) => {
    e.preventDefault();
    setBusy(true); setMsg(null);
    try {
      const r = await api(path, { method: "POST", body: new FormData(e.currentTarget) });
      setMsg(`✓ Imported ${JSON.stringify(r)}`);
      s.reload();
    } catch (err: any) { setMsg(`⚠ ${err.message}`); } finally { setBusy(false); }
  };
  const amfi = async () => {
    setBusy(true); setMsg(null);
    try { const r = await api("/funds/refresh-amfi", { method: "POST" }); setMsg(`✓ AMFI: ${r.schemes} schemes loaded`); s.reload(); }
    catch (err: any) { setMsg(`⚠ ${err.message}`); } finally { setBusy(false); }
  };

  return (
    <div>
      <PageHeader title="Data Sources" sub="Where every number comes from. Arth uses permitted access only: no scraping, no bypassing logins." />
      <div className="grid grid-cols-12 gap-3 p-6">
        <Panel className="col-span-12" title="Adapters (in priority order)" pad={false}>
          {s.loading ? <Loading /> : (
            <table className="tbl">
              <thead><tr><th>Adapter</th><th>Provides</th><th>Status</th><th>Notes</th></tr></thead>
              <tbody>{s.data?.adapters.map((a: any) => (
                <tr key={a.name}><td className="font-medium">{a.label}<div className="num text-[11px] text-faint">{a.name} · priority {a.priority}</div></td>
                  <td className="text-muted">{a.provides.join(", ")}</td>
                  <td><Badge kind={a.available ? "pos" : "neutral"}>{a.available ? "active" : "inactive"}</Badge></td>
                  <td className="text-[12px] text-muted">{a.notes}</td></tr>
              ))}</tbody>
            </table>
          )}
        </Panel>

        <Panel className="col-span-6" title="Import a Screener.in company export (.xlsx)">
          <form onSubmit={(e) => upload(e, "/upload/screener-company")} className="space-y-2">
            <input type="file" name="file" accept=".xlsx" required className="w-full" />
            <div className="grid grid-cols-3 gap-2">
              <input name="symbol" placeholder="NSE symbol, e.g. TRENT" />
              <input name="sector" placeholder="Sector" />
              <input name="industry" placeholder="Industry" />
            </div>
            <Button type="submit" kind="primary" disabled={busy}>Import</Button>
          </form>
          <ol className="mt-3 list-decimal space-y-1 pl-4 text-[12px] text-muted">
            <li>Screener.in has no public API. On a company page, use <em>Export to Excel</em> (a premium feature).</li>
            <li>Upload the file here. Arth reads the <span className="num">Data Sheet</span> tab (10+ years of P&amp;L, balance sheet and cash flow).</li>
            <li>Set the NSE symbol so licensed price data (Kite) can attach. Without it, the price is the one at export time, marked stale.</li>
            <li>Exports are for your personal research. Check Screener&apos;s terms before sharing derived data.</li>
          </ol>
        </Panel>

        <Panel className="col-span-6" title="Import a Screener.in screen export (.csv)">
          <form onSubmit={(e) => upload(e, "/upload/screener-screen")} className="space-y-2">
            <input type="file" name="file" accept=".csv" required className="w-full" />
            <Button type="submit" kind="primary" disabled={busy}>Import screen</Button>
          </form>
          <p className="mt-3 text-[12px] text-muted">Adds a broad universe snapshot (ratios only) to the Screener. Add columns such as ROCE, D/E, PEG, 5-year growth, promoter holding and pledge on Screener before exporting.</p>
          <div className="mt-5 border-t border-line pt-3">
            <div className="label mb-2">AMFI NAVs (public, end of day)</div>
            <Button onClick={amfi} disabled={busy}>Fetch latest NAVs from AMFI</Button>
            <p className="mt-2 text-[12px] text-muted">Loads every scheme&apos;s latest NAV. NAV history (≤90 days per request) is backfilled by the worker. Expense ratios, holdings and managers come from AMC factsheets.</p>
          </div>
        </Panel>

        {msg && <div className="col-span-12 border border-line bg-panel px-3 py-2 text-[12.5px]">{msg}</div>}

        <Panel className="col-span-12" title="Licensed live prices">
          <p className="text-[12.5px] text-muted">Short-term (technical) mode needs fresh real prices. Arth includes a Zerodha Kite Connect adapter. The paid Connect plan includes live and historical data, and the free Personal plan has none. Set <span className="num">KITE_API_KEY</span> and <span className="num">KITE_ACCESS_TOKEN</span> on the backend. Kite data is for personal use, and redistributing it breaches exchange data policy. For a multi-user product, license data from NSE Data &amp; Analytics or a vendor.</p>
        </Panel>
      </div>
    </div>
  );
}
