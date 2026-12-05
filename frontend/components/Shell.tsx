"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ReactNode, useEffect, useState } from "react";
import { api, PREVIEW } from "../lib/api";
import { go, useHashPath } from "../lib/nav";
import PreviewRouter from "./PreviewRouter";

const NAV = [
  { href: "/", label: "Dashboard", key: "D" },
  { href: "/research", label: "AI Research", key: "R" },
  { href: "/screener", label: "Screener", key: "S" },
  { href: "/radar", label: "Opportunity Radar", key: "O" },
  { href: "/funds", label: "Mutual Funds", key: "M" },
  { href: "/portfolio", label: "Portfolio", key: "P" },
  { href: "/watchlist", label: "Watchlist", key: "W" },
  { href: "/library", label: "Research Library", key: "L" },
  { href: "/sources", label: "Data Sources", key: "⚙" },
];

export default function Shell({ children }: { children: ReactNode }) {
  const nextPath = usePathname();
  const hashPath = useHashPath();
  const path = PREVIEW ? hashPath : nextPath;
  const nextRouter = useRouter();
  const router = { push: (h: string) => (PREVIEW ? go(h) : nextRouter.push(h)) };
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<any[]>([]);
  const [health, setHealth] = useState<any>(null);
  const [light, setLight] = useState(false);

  useEffect(() => {
    const saved = typeof window !== "undefined" ? window.localStorage.getItem("arth-theme") : null;
    if (saved === "light") { setLight(true); document.documentElement.classList.add("light"); }
    api("/health").then(setHealth).catch(() => setHealth({ ok: false }));
  }, []);

  useEffect(() => {
    if (!q.trim()) { setHits([]); return; }
    const t = setTimeout(() => api(`/companies?q=${encodeURIComponent(q)}`).then((r) => setHits(r.slice(0, 8))).catch(() => {}), 150);
    return () => clearTimeout(t);
  }, [q]);

  const toggle = () => {
    const next = !light;
    setLight(next);
    document.documentElement.classList.toggle("light", next);
    try { window.localStorage.setItem("arth-theme", next ? "light" : "dark"); } catch {}
  };

  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 flex h-screen w-[200px] shrink-0 flex-col border-r border-line bg-panel">
        <div className="flex items-baseline gap-2 border-b border-line px-4 py-3.5">
          <span className="text-[15px] font-semibold tracking-tight">Arth</span>
          <span className="label !text-[9.5px]">Research · India</span>
        </div>
        <nav className="flex-1 py-2">
          {NAV.map((n) => {
            const active = n.href === "/" ? path === "/" : path.startsWith(n.href);
            return (
              <Link key={n.href} href={n.href}
                className={`flex items-center justify-between border-l-2 px-4 py-[7px] text-[12.5px] ${active ? "border-accent bg-panel2 text-ink" : "border-transparent text-muted hover:text-ink"}`}>
                {n.label}<span className="num text-[10px] text-faint">{n.key}</span>
              </Link>
            );
          })}
        </nav>
        <div className="space-y-1.5 border-t border-line px-4 py-3 text-[11px] text-muted">
          <div className="flex justify-between"><span>Data</span><span className={health?.demo_mode ? "text-neg" : "text-pos"}>{health ? (health.demo_mode ? "Demo + uploads" : "Live adapters") : "…"}</span></div>
          <div className="flex justify-between"><span>AI</span><span className={health?.ai ? "text-pos" : "text-warn"}>{health ? (health.ai ? "Claude" : "Offline mode") : "…"}</span></div>
          <button onClick={toggle} className="mt-1 w-full border border-line py-1 text-[11px] hover:border-accent">{light ? "Dark mode" : "Light mode"}</button>
          <p className="pt-1 text-[10px] leading-snug text-faint">Research, not personalised advice. Not SEBI-registered.</p>
        </div>
      </aside>
      <div className="min-w-0 flex-1">
        <div className="sticky top-0 z-20 flex items-center gap-3 border-b border-line bg-bg/90 px-6 py-2 backdrop-blur">
          <div className="relative w-[360px]">
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search company or symbol…"
              onKeyDown={(e) => { if (e.key === "Enter" && hits[0]) { router.push(`/stock/${hits[0].symbol}`); setQ(""); } }}
              className="w-full" />
            {hits.length > 0 && (
              <div className="absolute left-0 right-0 top-full z-30 mt-1 border border-line2 bg-panel shadow-xl">
                {hits.map((h) => (
                  <button key={h.symbol} onClick={() => { router.push(`/stock/${h.symbol}`); setQ(""); }}
                    className="flex w-full items-center justify-between px-3 py-1.5 text-left hover:bg-panel2">
                    <span><span className="num text-accent">{h.symbol}</span> <span className="text-muted">{h.name}</span></span>
                    {h.synthetic && <span className="text-[10px] text-neg">DEMO</span>}
                  </button>
                ))}
              </div>
            )}
          </div>
          <div className="ml-auto text-[11px] text-faint">{PREVIEW ? "Read-only preview · snapshot of synthetic demo data" : "Every figure shows its source and freshness"}</div>
        </div>
        <main>{PREVIEW ? <PreviewRouter path={path} /> : children}</main>
      </div>
    </div>
  );
}
