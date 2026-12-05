"use client";
import Link from "next/link";
import { ReactNode } from "react";
import { fmtDate, n, scoreTone } from "../lib/format";

export function PageHeader({ title, sub, right }: { title: string; sub?: ReactNode; right?: ReactNode }) {
  return (
    <div className="flex items-end justify-between gap-4 border-b border-line px-6 pb-3 pt-5">
      <div>
        <h1 className="text-[17px] font-semibold tracking-tight">{title}</h1>
        {sub && <div className="mt-0.5 text-[12.5px] text-muted">{sub}</div>}
      </div>
      {right && <div className="flex items-center gap-2">{right}</div>}
    </div>
  );
}

export function Panel({ title, right, children, className = "", pad = true }: { title?: ReactNode; right?: ReactNode; children: ReactNode; className?: string; pad?: boolean }) {
  return (
    <section className={`border border-line bg-panel ${className}`}>
      {title && (
        <header className="flex items-center justify-between border-b border-line px-3 py-2">
          <div className="label">{title}</div>
          {right}
        </header>
      )}
      <div className={pad ? "p-3" : ""}>{children}</div>
    </section>
  );
}

export function Stat({ label, value, sub, className = "" }: { label: string; value: ReactNode; sub?: ReactNode; className?: string }) {
  return (
    <div className={`min-w-0 ${className}`}>
      <div className="label truncate">{label}</div>
      <div className="num mt-0.5 text-[15px] font-medium">{value}</div>
      {sub && <div className="mt-0.5 text-[11.5px] text-muted">{sub}</div>}
    </div>
  );
}

const BADGE: Record<string, string> = {
  neutral: "border-line2 text-muted",
  accent: "border-accent/60 text-accent",
  pos: "border-pos/50 text-pos",
  neg: "border-neg/50 text-neg",
  warn: "border-warn/50 text-warn",
  info: "border-info/50 text-info",
};
export function Badge({ children, kind = "neutral", title }: { children: ReactNode; kind?: keyof typeof BADGE | string; title?: string }) {
  return <span title={title} className={`inline-flex items-center gap-1 whitespace-nowrap border px-1.5 py-[1px] text-[10.5px] font-medium uppercase tracking-wide ${BADGE[kind] || BADGE.neutral}`}>{children}</span>;
}

const FRESH: Record<string, [string, string]> = {
  realtime: ["pos", "Real-time"], delayed: ["warn", "Delayed"], eod: ["info", "End of day"], periodic: ["info", "Periodic filing"],
  stale: ["warn", "Stale"], synthetic: ["neg", "Synthetic demo"],
};
export function FreshBadge({ f }: { f?: string | null }) {
  if (!f) return <Badge>Unknown freshness</Badge>;
  const [k, l] = FRESH[f] || ["neutral", f];
  return <Badge kind={k}>{l}</Badge>;
}

export function ScoreCell({ s }: { s: number | null | undefined }) {
  return <span className={`num font-medium ${scoreTone(s)}`}>{s === null || s === undefined ? "N/A" : n(s, 1)}</span>;
}

export function ScoreBar({ label, value, invert = false, note }: { label: string; value: number | null | undefined; invert?: boolean; note?: string }) {
  const v = value ?? null;
  const good = v === null ? null : invert ? 10 - v : v;
  const color = good === null ? "bg-line2" : good >= 7 ? "bg-pos" : good >= 4.5 ? "bg-warn" : "bg-neg";
  return (
    <div title={note}>
      <div className="flex items-baseline justify-between"><span className="label">{label}</span><span className="num text-[13px]">{v === null ? "N/A" : `${n(v, 1)}/10`}</span></div>
      <div className="mt-1 h-[3px] w-full bg-panel2"><div className={`h-full ${color}`} style={{ width: `${(v ?? 0) * 10}%` }} /></div>
    </div>
  );
}

export function Loading({ what = "Loading" }: { what?: string }) {
  return <div className="px-6 py-10 text-muted"><span className="num">▍</span> {what}…</div>;
}
export function ErrorBox({ error }: { error: string }) {
  return <div className="m-6 border border-neg/40 bg-neg/5 px-3 py-2 text-neg">⚠ {error}</div>;
}

export function Button({ children, onClick, kind = "default", type = "button", disabled }: { children: ReactNode; onClick?: () => void; kind?: "default" | "primary" | "ghost"; type?: "button" | "submit"; disabled?: boolean }) {
  const cls = kind === "primary" ? "bg-accent text-accentink border-accent hover:brightness-110" : kind === "ghost" ? "border-transparent text-muted hover:text-ink" : "border-line2 hover:border-accent hover:text-accent";
  return <button type={type} disabled={disabled} onClick={onClick} className={`border px-2.5 py-1 text-[12px] font-medium transition-colors disabled:opacity-40 ${cls}`}>{children}</button>;
}

export function SyntheticBanner({ show }: { show: boolean }) {
  if (!show) return null;
  return (
    <div className="border-b border-neg/30 bg-neg/[0.06] px-6 py-1.5 text-[12px] text-neg">
      Synthetic demo data. These companies are fictitious and the figures aren't real. Upload Screener.in exports on the <Link href="/sources" className="underline">Data sources</Link> page to research real companies.
    </div>
  );
}

export function SourceList({ sources }: { sources: any[] }) {
  if (!sources?.length) return <div className="text-muted">No sources recorded.</div>;
  return (
    <table className="tbl">
      <thead><tr><th>Source</th><th>Tag</th><th>Freshness</th><th>Period</th><th>Retrieved</th></tr></thead>
      <tbody>
        {sources.map((s) => (
          <tr key={s.id}>
            <td>{s.url ? <a className="hover:text-accent" href={s.url} target="_blank" rel="noreferrer">{s.label}</a> : s.label}{s.note && <div className="text-[11.5px] text-muted">{s.note}</div>}</td>
            <td className="num text-muted">{s.id}</td>
            <td><FreshBadge f={s.freshness} /></td>
            <td className="text-muted">{s.reporting_period || "—"}</td>
            <td className="num text-muted">{fmtDate(s.retrieved_at)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="px-3 py-6 text-center text-muted">{children}</div>;
}
