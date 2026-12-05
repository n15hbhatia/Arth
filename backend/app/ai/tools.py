"""Tools exposed to Claude. Each returns {data, sources, warnings}. The AI reaches data ONLY through these."""
from __future__ import annotations

import json
from typing import Any, Callable

from app.analytics import mutual_funds, screener, technicals
from app.analytics.portfolio import analyze_portfolio
from app.analytics.report import build_report, compare
from app.data.registry import DataRegistry
from app.db.store import Store
from app.models import Holding

TOOL_SPECS = [
    {"name": "search_companies", "description": "Find companies in Arth's data by name, symbol, sector or industry substring. Empty query lists all.",
     "input_schema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
    {"name": "get_company_report", "description": "Full research report for one company: business, 10y financial metrics, valuation (DCF, reverse DCF, Graham, EPV), 12 investor-framework scores with reasons, red flags, ratings, category, confidence, thesis triggers, sources.",
     "input_schema": {"type": "object", "properties": {"symbol": {"type": "string"},
                      "sections": {"type": "array", "items": {"type": "string"}, "description": "Optional subset: business, metrics, valuation, frameworks, red_flags, ratings, technicals, financials, thesis"}},
                      "required": ["symbol"]}},
    {"name": "compare_companies", "description": "Side-by-side metrics, ratings and framework scores for 2–5 companies.",
     "input_schema": {"type": "object", "properties": {"symbols": {"type": "array", "items": {"type": "string"}}}, "required": ["symbols"]}},
    {"name": "run_screen", "description": "Screen the universe with metric filters, or a preset. Fields: " + ", ".join(screener.FIELDS) + ", mcap_bucket ('Small cap'|'Mid cap'|'Large cap'). Presets: " + ", ".join(screener.PRESETS),
     "input_schema": {"type": "object", "properties": {
         "filters": {"type": "array", "items": {"type": "object", "properties": {"field": {"type": "string"}, "op": {"type": "string", "enum": list(screener.OPS)}, "value": {}}, "required": ["field", "op", "value"]}},
         "preset": {"type": "string"}, "sort": {"type": "string"}}}},
    {"name": "get_technicals", "description": "Technical indicators (DMAs, RSI, MACD, ATR, momentum, relative strength, support/resistance) and — only if price data is fresh and real — a swing setup with entry/stop/targets.",
     "input_schema": {"type": "object", "properties": {"symbol": {"type": "string"}}, "required": ["symbol"]}},
    {"name": "list_funds", "description": "List mutual funds, optionally filtered by category substring.",
     "input_schema": {"type": "object", "properties": {"category": {"type": "string"}}}},
    {"name": "get_fund_report", "description": "Mutual fund analysis: returns, rolling returns, volatility, Sharpe, Sortino, drawdown, alpha/beta, tracking error, expense, concentration, flags, suitability.",
     "input_schema": {"type": "object", "properties": {"scheme_code": {"type": "string"}}, "required": ["scheme_code"]}},
    {"name": "fund_overlap", "description": "Portfolio overlap between two funds.",
     "input_schema": {"type": "object", "properties": {"a": {"type": "string"}, "b": {"type": "string"}}, "required": ["a", "b"]}},
    {"name": "analyze_my_portfolio", "description": "Analyse the user's saved holdings: allocation, concentration, duplicated exposure, overlap, risk, thesis-vs-price checks.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "get_macro", "description": "Latest macro snapshot (repo rate & trend, CPI, GDP, USD/INR, Brent, FII/DII flows) with source.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "search_library", "description": "Search the user's saved theses and notes.",
     "input_schema": {"type": "object", "properties": {"symbol": {"type": "string"}}}},
]


class ToolBox:
    def __init__(self, reg: DataRegistry, store: Store):
        self.reg, self.store = reg, store
        self.calls: list[dict] = []

    def _src(self, ids) -> list[dict]:
        out = []
        for i in ids:
            s = self.reg.source(i) if i else None
            if s:
                out.append(s.model_dump(mode="json"))
        return out

    def run(self, name: str, args: dict) -> dict:
        fn: Callable = getattr(self, f"t_{name}", None)
        if fn is None:
            res = {"error": f"Unknown tool {name}"}
        else:
            try:
                res = fn(**args)
            except Exception as e:  # surface failures to the model instead of crashing
                res = {"error": f"{type(e).__name__}: {e}"}
        self.calls.append({"tool": name, "args": args, "ok": "error" not in res})
        return res

    def t_search_companies(self, query: str = ""):
        q = query.lower().strip()
        rows = [s for s in self.reg.list_symbols() if not q or any(q in str(s[k]).lower() for k in ("symbol", "name", "sector", "industry"))]
        return {"data": rows, "warnings": ["Entries with synthetic=true are fictitious demo companies."] if any(r["synthetic"] for r in rows) else []}

    def t_get_company_report(self, symbol: str, sections: list[str] | None = None):
        c = self.reg.get_company(symbol)
        if not c:
            return {"error": f"No data for '{symbol}'. Upload a Screener.in export for it, or use search_companies.",
                    "data": None}
        r = build_report(c, self.reg)
        if sections:
            keep = {"symbol", "name", "sector", "industry", "synthetic", "price", "category", "category_reason", "confidence", "sources", "disclosure"}
            keep |= set(sections)
            if "frameworks" in sections:
                keep.add("framework_conflicts")
            r = {k: v for k, v in r.items() if k in keep}
        r.pop("price_series", None)
        if "financials" in r:
            r["financials"] = {"annual": r["financials"]["annual"][-6:], "quarterly": r["financials"]["quarterly"][-4:],
                               "shareholding": r["financials"]["shareholding"][-3:], "note": "Trimmed to recent periods."}
        return {"data": r, "sources": r.get("sources", []),
                "warnings": ["SYNTHETIC DEMO COMPANY — figures are fictitious."] if r.get("synthetic") else []}

    def t_compare_companies(self, symbols: list[str]):
        reps, missing = [], []
        for s in symbols[:5]:
            c = self.reg.get_company(s)
            (reps.append(build_report(c, self.reg)) if c else missing.append(s))
        srcs = {x["id"]: x for r in reps for x in r["sources"]}
        return {"data": compare(reps) if reps else None, "missing": missing, "sources": list(srcs.values())}

    def t_run_screen(self, filters: list | None = None, preset: str | None = None, sort: str | None = None):
        f = filters or []
        if preset:
            if preset not in screener.PRESETS:
                return {"error": f"Unknown preset {preset}"}
            f = screener.PRESETS[preset]["filters"] + [(x["field"], x["op"], x["value"]) for x in f]
        res = screener.run_screen(self.reg, f, sort=sort or "roce_avg_5")
        res["results"] = [{k: v for k, v in r.items() if k in ("symbol", "name", "sector", "mcap_cr", "mcap_bucket", "pe", "peg", "roce_avg_5",
                                                                  "roce_trend", "rev_cagr_5", "profit_cagr_5", "de", "cash_conversion_5", "red_flags", "synthetic")}
                          for r in res["results"]]
        return {"data": res}

    def t_get_technicals(self, symbol: str):
        c = self.reg.get_company(symbol)
        if not c:
            return {"error": f"No data for {symbol}"}
        idx, _ = self.reg.get_index()
        t = technicals.analyze(c.price_history, c.price.freshness if c.price else None, benchmark=idx)
        t.pop("series", None)
        return {"data": t, "sources": self._src([c.price_source_id])}

    def t_list_funds(self, category: str | None = None):
        fs = self.reg.list_funds()
        if category:
            fs = [f for f in fs if category.lower() in f.category.lower()]
        return {"data": [{"scheme_code": f.scheme_code, "name": f.name, "category": f.category, "plan": f.plan,
                          "expense_ratio": f.expense_ratio, "aum_cr": f.aum_cr} for f in fs[:60]],
                "note": f"{len(fs)} funds matched; first 60 shown."}

    def t_get_fund_report(self, scheme_code: str):
        f = self.reg.get_fund(scheme_code)
        if not f:
            return {"error": f"Fund {scheme_code} not found"}
        idx, _ = self.reg.get_index()
        r = mutual_funds.analyze_fund(f, idx if (f.source_id or "").startswith("demo") else None)
        r.pop("nav_series", None)
        r.pop("benchmark_series", None)
        return {"data": r, "sources": self._src([f.source_id])}

    def t_fund_overlap(self, a: str, b: str):
        fa, fb = self.reg.get_fund(a), self.reg.get_fund(b)
        if not fa or not fb:
            return {"error": "Fund not found"}
        return {"data": mutual_funds.overlap(fa, fb), "sources": self._src([fa.source_id])}

    def t_analyze_my_portfolio(self):
        hs = [Holding(**h) for h in self.store.holdings()]
        if not hs:
            return {"data": None, "error": "No holdings saved. Ask the user to add them on the Portfolio page."}
        return {"data": analyze_portfolio(hs, self.reg)}

    def t_get_macro(self):
        m = self.reg.get_macro()
        return {"data": m.model_dump() if m else None, "sources": self._src([m.source_id] if m else [])}

    def t_search_library(self, symbol: str | None = None):
        return {"data": [{k: (str(v) if k == "created_at" else v) for k, v in n.items() if k != "payload"}
                         for n in self.store.list_notes(symbol=symbol)][:20]}


def to_json(x: Any, limit: int = 60000) -> str:
    s = json.dumps(x, default=str)
    return s if len(s) <= limit else s[:limit] + '..."[truncated]"'
