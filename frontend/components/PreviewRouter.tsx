"use client";
import DashboardView from "./DashboardView";
import Research from "../app/research/page";
import Screener from "../app/screener/page";
import Radar from "../app/radar/page";
import Funds from "../app/funds/page";
import Portfolio from "../app/portfolio/page";
import Watchlist from "../app/watchlist/page";
import Library from "../app/library/page";
import Sources from "../app/sources/page";
import StockView from "../app/stock/[symbol]/StockView";

const PAGES: Record<string, () => React.ReactElement> = {
  "/research": Research, "/screener": Screener, "/radar": Radar, "/funds": Funds, "/portfolio": Portfolio,
  "/watchlist": Watchlist, "/library": Library, "/sources": Sources,
};

export default function PreviewRouter({ path }: { path: string }) {
  if (path.startsWith("/stock/")) return <StockView key={path} symbol={path.slice(7)} />;
  const P = PAGES[path];
  return P ? <P key={path} /> : <DashboardView />;
}
