"""Metric-based screener + Opportunity Radar presets."""
from __future__ import annotations

import operator
from typing import Any

from app.analytics.ratios import compute_metrics
from app.analytics.redflags import detect
from app.data.registry import DataRegistry

OPS = {">": operator.gt, ">=": operator.ge, "<": operator.lt, "<=": operator.le, "==": operator.eq, "!=": operator.ne}

FIELDS = {
    "mcap_cr": "Market cap (₹ cr)", "pe": "P/E", "pb": "P/B", "peg": "PEG", "ev_ebitda": "EV/EBITDA", "fcf_yield": "FCF yield %",
    "roce_latest": "ROCE % (latest)", "roce_avg_5": "ROCE % (5y avg)", "roce_trend": "ROCE trend (pp/yr)", "roe_avg_5": "ROE % (5y avg)",
    "de": "Debt/Equity", "interest_coverage": "Interest coverage", "rev_cagr_3": "Sales CAGR 3y %", "rev_cagr_5": "Sales CAGR 5y %",
    "profit_cagr_3": "Profit CAGR 3y %", "profit_cagr_5": "Profit CAGR 5y %", "opm_latest": "OPM %", "opm_trend": "OPM trend (pp/yr)",
    "cash_conversion_5": "Cash conversion (CFO/PAT 5y)", "fcf_positive_ratio": "Share of years FCF>0", "promoter_latest": "Promoter %",
    "pledged": "Pledged %", "fii_dii_change": "Institutional holding change (pp)", "share_cagr_5": "Share count CAGR %",
}

PRESETS: dict[str, dict[str, Any]] = {
    "improving_roce_cash": {"label": "Small caps: improving ROCE + strong cash flow",
                            "filters": [("mcap_bucket", "==", "Small cap"), ("roce_trend", ">", 0), ("cash_conversion_5", ">", 0.8)]},
    "quality_reasonable": {"label": "Quality at a reasonable price",
                           "filters": [("roce_avg_5", ">", 18), ("de", "<", 0.5), ("peg", "<", 1.8)]},
    "undervalued_strong_bs": {"label": "Undervalued with strong balance sheets",
                              "filters": [("de", "<", 0.3), ("pe", "<", 25), ("fcf_yield", ">", 2)]},
    "compounders": {"label": "Possible decade compounders",
                    "filters": [("roce_avg_5", ">", 18), ("rev_cagr_5", ">", 12), ("fcf_positive_ratio", ">=", 0.7), ("opm_trend", ">=", -0.3)]},
    "emerging_growth": {"label": "Emerging high growth (small/mid)",
                        "filters": [("rev_cagr_3", ">", 20), ("profit_cagr_3", ">", 20), ("pledged", "<", 5)]},
    "not_rerated": {"label": "Improving fundamentals, not yet re-rated",
                    "filters": [("roce_trend", ">", 0), ("opm_trend", ">", 0), ("peg", "<", 1.2)]},
}


def _universe(reg: DataRegistry) -> list[dict]:
    rows = []
    for s in reg.list_symbols():
        c = reg.get_company(s["symbol"])
        if not c:
            continue
        m = compute_metrics(c)
        flags = detect(c, m)
        rows.append({"symbol": c.symbol, "name": c.name, "sector": c.sector, "industry": c.industry,
                     "synthetic": s["synthetic"], "tailwinds": c.tailwinds, "red_flags": len(flags),
                     "high_flags": sum(1 for f in flags if f["severity"] == "high"),
                     **{k: m.get(k) for k in list(FIELDS) + ["mcap_bucket", "price"]}})
    sx = reg.by_name("screener_export")
    if sx:
        extra, _ = sx.universe()
        seen = {r["symbol"] for r in rows}
        rows += [dict(r, synthetic=False, partial=True) for r in extra if r.get("symbol") not in seen]
    return rows


def run_screen(reg: DataRegistry, filters: list, sort: str | None = None, desc: bool = True) -> dict:
    out, rows = [], _universe(reg)
    for r in rows:
        ok = True
        for f in filters:
            field, op, val = (f["field"], f["op"], f["value"]) if isinstance(f, dict) else f
            v = r.get(field)
            if v is None or not OPS[op](v, val):
                ok = False
                break
        if ok:
            out.append(r)
    if sort:
        out.sort(key=lambda r: (r.get(sort) is None, -(r.get(sort) or 0) if desc else (r.get(sort) or 0)))
    return {"count": len(out), "universe": len(rows), "results": out,
            "note": "Companies missing a filtered metric are excluded, not assumed to pass."}


def radar(reg: DataRegistry) -> dict:
    """Groups companies by preset and separates evidence-backed ideas from speculative ones."""
    rows = _universe(reg)
    out = {}
    for key, p in PRESETS.items():
        res = run_screen(reg, p["filters"], sort="roce_avg_5")["results"]
        for r in res:
            r["tier"] = "speculative" if r["high_flags"] or (r.get("profit_cagr_3") or 0) > 60 else "evidence-backed"
        out[key] = {"label": p["label"], "filters": [{"field": a, "op": b, "value": c} for a, b, c in p["filters"]], "results": res}
    return {"presets": out, "universe": len(rows),
            "note": "Screens surface candidates for research, not recommendations. Each needs a full report and a reading of the filings."}
