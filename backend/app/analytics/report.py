"""Builds the full stock research report from a CompanyData object."""
from __future__ import annotations

from app.analytics import frameworks, redflags, technicals, valuation, verdict
from app.analytics.ratios import compute_metrics, round_metrics
from app.data.registry import DataRegistry
from app.models import CompanyData, Freshness

DISCLOSURE = ("Research output for education and analysis, not personalised investment advice. Arth is not "
              "SEBI-registered. Past performance and backtests don't guarantee future results. Verify figures "
              "against primary filings before acting.")


def build_report(c: CompanyData, reg: DataRegistry) -> dict:
    m = compute_metrics(c)
    idx, _ = reg.get_index()
    price_fresh = c.price.freshness if c.price else None
    tech = technicals.analyze(c.price_history, price_fresh, benchmark=idx) if c.price_history else {"available": False}
    val = valuation.value_company(c, m)
    flags = redflags.detect(c, m)
    m["_mos"] = val.get("margin_of_safety_pct")
    m["_redflag_count"] = sum(1 for f in flags if f["severity"] in ("high", "medium"))
    macro = reg.get_macro()
    scores = frameworks.score_all(c, m, tech, macro)
    conf = verdict.confidence(c, m)
    r = verdict.ratings(c, m, val, flags, tech)
    cat, why = verdict.classify(r, m, flags, conf["level"] if conf["level"] != "Demo" else "Medium")
    sources = {s.id: s.model_dump(mode="json") for s in c.sources}
    if macro and macro.source_id and reg.source(macro.source_id):
        sources[macro.source_id] = reg.source(macro.source_id).model_dump(mode="json")
    synthetic = any(s.freshness == Freshness.synthetic for s in c.sources)

    tech_public = {k: v for k, v in tech.items() if k != "series"}
    return {
        "symbol": c.symbol, "name": c.name, "exchange": c.exchange, "sector": c.sector, "industry": c.industry,
        "synthetic": synthetic,
        "business": {"description": c.description, "revenue_streams": c.revenue_streams, "customers": c.customers,
                     "moat_notes": c.moat_notes, "tailwinds": c.tailwinds,
                     "note": None if c.description else "No business description loaded. Add one from the annual report."},
        "price": c.price.model_dump(mode="json") if c.price else None,
        "metrics": round_metrics({k: v for k, v in m.items() if not k.startswith("_")}),
        "financials": {"annual": [a.model_dump() for a in c.annual], "quarterly": [q.model_dump() for q in c.quarterly],
                       "shareholding": [s.model_dump() for s in c.shareholding],
                       "source_id": c.fundamentals_source_id},
        "valuation": val,
        "technicals": tech_public,
        "price_series": tech.get("series", []),
        "frameworks": scores,
        "framework_conflicts": frameworks.conflicts(scores),
        "red_flags": flags,
        "ratings": r,
        "category": cat, "category_reason": why,
        "confidence": conf,
        "thesis": verdict.thesis_triggers(c, m, val),
        "peers": c.peers,
        "macro": macro.model_dump() if macro else None,
        "sources": list(sources.values()),
        "disclosure": DISCLOSURE,
    }


def compare(reports: list[dict]) -> dict:
    keys = ["mcap_cr", "pe", "pb", "ev_ebitda", "peg", "fcf_yield", "roce_avg_5", "roe_avg_5", "de", "rev_cagr_5",
            "profit_cagr_5", "opm_latest", "cash_conversion_5", "promoter_latest", "pledged"]
    rows = []
    for k in keys:
        rows.append({"metric": k, "values": {r["symbol"]: r["metrics"].get(k) for r in reports}})
    return {"symbols": [r["symbol"] for r in reports], "rows": rows,
            "ratings": {r["symbol"]: r["ratings"] for r in reports},
            "categories": {r["symbol"]: r["category"] for r in reports},
            "frameworks": {r["symbol"]: {f["investor"]: f["score"] for f in r["frameworks"]} for r in reports}}
