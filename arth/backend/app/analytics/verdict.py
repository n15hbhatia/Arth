"""Combines metrics, valuation, frameworks and red flags into ratings, a category, and a confidence level.

Confidence measures data completeness and source reliability, NOT the likelihood the stock rises.
"""
from __future__ import annotations

from typing import Optional

from app.models import CompanyData, Freshness

CATEGORIES = [
    "High-quality business at an attractive valuation",
    "High-quality business but expensive",
    "Emerging growth opportunity",
    "Undervalued but financially risky",
    "Speculative opportunity",
    "Avoid or insufficient evidence",
]


def _clip(x: float) -> float:
    return round(max(0.0, min(10.0, x)), 1)


def _interp(v: Optional[float], lo: float, hi: float) -> Optional[float]:
    if v is None:
        return None
    return _clip((v - lo) / (hi - lo) * 10)


def _avg(*xs):
    vals = [x for x in xs if x is not None]
    return round(sum(vals) / len(vals), 1) if vals else None


def ratings(c: CompanyData, m: dict, val: dict, flags: list[dict], tech: dict | None) -> dict:
    hi = sum(1 for f in flags if f["severity"] == "high")
    med = sum(1 for f in flags if f["severity"] == "medium")
    if c.is_financial:
        quality = _avg(_interp(m.get("roe_avg_5"), 8, 20), None if m.get("profit_cv") is None else _clip(10 - m["profit_cv"] * 20))
        health = None
    else:
        quality = _avg(_interp(m.get("roce_avg_5"), 8, 30),
                       None if m.get("opm_cv") is None else _clip(10 - m["opm_cv"] * 40),
                       None if m.get("fcf_positive_ratio") is None else m["fcf_positive_ratio"] * 10)
        health = _avg(None if m.get("de") is None else _clip(10 - m["de"] * 6),
                      _interp(m.get("interest_coverage"), 1.5, 12) if m.get("interest_coverage") is not None else (10.0 if m.get("de") == 0 else None),
                      _interp(m.get("cash_conversion_5"), 0.4, 1.0))
        if health is not None:
            health = _clip(health - hi * 1.5)
    growth = _avg(_interp(m.get("rev_cagr_5"), 0, 25), _interp(m.get("profit_cagr_5"), 0, 30), _interp(m.get("rev_cagr_3"), 0, 25))
    mos = val.get("margin_of_safety_pct")
    peg = m.get("peg")
    valuation = _avg(_interp(mos, -60, 40), None if peg is None else _clip(10 - (peg - 0.5) * 4))
    vol = tech.get("volatility_ann_pct") if tech and tech.get("available") else None
    risk_score = _clip(2 + hi * 2.5 + med * 1.0 + (0 if vol is None else max(0, (vol - 25) / 5)))  # higher = riskier
    parts = [(quality, .3), (health, .2), (growth, .2), (valuation, .2)]
    num = sum(x * w for x, w in parts if x is not None)
    den = sum(w for x, w in parts if x is not None)
    overall = _clip(num / den - (risk_score - 5) * 0.1 * 1.0) if den else None
    return {"business_quality": quality, "financial_health": health, "growth": growth, "valuation": valuation,
            "risk": risk_score, "overall": overall,
            "notes": {"risk": "Higher = riskier", "financial_health": "N/A for lenders (needs bank metrics)" if c.is_financial else None}}


def classify(r: dict, m: dict, flags: list[dict], confidence: str) -> tuple[str, str]:
    q, h, g, v, risk = r["business_quality"], r["financial_health"], r["growth"], r["valuation"], r["risk"]
    hi = sum(1 for f in flags if f["severity"] == "high")
    if confidence == "Low" or q is None or v is None:
        return CATEGORIES[5], "Not enough reliable data to classify."
    if hi >= 2 and (v or 0) >= 6:
        return CATEGORIES[3], "Valuation looks cheap, but there are multiple high-severity financial red flags."
    if q >= 7 and v >= 6 and hi == 0:
        return CATEGORIES[0], "Strong returns on capital and consistency, priced below the central intrinsic estimate."
    if q >= 7 and v < 6:
        return CATEGORIES[1], "Quality is strong, but the price already discounts much of the expected growth."
    if (g or 0) >= 6.5 and (m.get("mcap_bucket") in ("Small cap", "Mid cap")) and hi == 0:
        return CATEGORIES[2], "Fast growth from a small base with acceptable financial health. Execution must continue."
    if risk >= 7 or (m.get("loss_years") or 0) >= 2:
        return CATEGORIES[4], "High risk and volatility. The outcome depends on uncertain execution."
    if hi >= 1 and (v or 0) >= 6:
        return CATEGORIES[3], "Cheap on valuation, with financial risks that need monitoring."
    return CATEGORIES[5], "No clear edge on quality, growth or valuation."


def confidence(c: CompanyData, m: dict) -> dict:
    pts, reasons = 0, []
    yrs = m.get("years_available", 0)
    pts += 3 if yrs >= 10 else 2 if yrs >= 5 else 0
    reasons.append(f"{yrs} years of annual data")
    if c.quarterly:
        pts += 1
        reasons.append("Quarterly results available")
    if c.shareholding:
        pts += 1
        reasons.append("Shareholding data available")
    if c.price_history:
        pts += 1
    if any(a.cfo is not None for a in c.annual):
        pts += 1
    fresh = {s.freshness for s in c.sources}
    if Freshness.synthetic in fresh:
        reasons.append("SYNTHETIC DEMO DATA: confidence capped")
        level = "Demo"
    else:
        if Freshness.stale in fresh:
            pts -= 2
            reasons.append("Some data is stale")
        level = "High" if pts >= 6 else "Medium" if pts >= 4 else "Low"
    reasons.append("Qualitative inputs (moat, management, industry) aren't verified by Arth. Read filings.")
    return {"level": level, "points": pts, "reasons": reasons,
            "meaning": "Measures data completeness and source reliability, not the chance the stock goes up."}


def thesis_triggers(c: CompanyData, m: dict, val: dict) -> dict:
    strengthen, invalidate = [], []
    if m.get("roce_latest") is not None:
        strengthen.append(f"ROCE holds above {max(15, (m['roce_latest'] or 0) - 3):.0f}% while growth continues")
        invalidate.append(f"ROCE falls below {max(10, (m['roce_latest'] or 0) - 8):.0f}% for two consecutive years")
    if m.get("rev_cagr_3") is not None:
        invalidate.append(f"Sales growth falls well below the 3-year trend of {m['rev_cagr_3']:.0f}% without a temporary cause")
    if m.get("cash_conversion_5") is not None:
        strengthen.append("Operating cash flow keeps pace with reported profit (cash conversion > 80%)")
        invalidate.append("Receivables or inventory grow much faster than sales")
    if (m.get("pledged") or 0) > 0:
        strengthen.append("Promoter pledge is released")
    invalidate.append("Any increase in promoter pledge, or a related-party transaction concern in filings")
    if val.get("reverse_dcf_implied_growth_pct") is not None:
        strengthen.append(f"Actual FCF growth exceeds the ~{val['reverse_dcf_implied_growth_pct']:.0f}%/yr the price implies")
    if m.get("de") is not None and m["de"] > 0.5:
        strengthen.append("Net debt falls from internal cash flow, not equity dilution")
    return {"strengthen": strengthen, "invalidate": invalidate}
