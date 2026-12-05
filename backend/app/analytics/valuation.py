"""Valuation models. Every output lists the assumptions used so they can be challenged."""
from __future__ import annotations

import math
from typing import Optional

from app.config import settings
from app.models import CompanyData


def dcf_per_share(fcf0: float, growth: float, years: int, terminal_g: float, discount: float,
                  net_debt: float, shares: float) -> Optional[float]:
    """Two-stage FCF-to-firm DCF. Rates in %. Returns equity value per share."""
    if shares <= 0 or fcf0 <= 0 or discount <= terminal_g:
        return None
    r, g, tg = discount / 100, growth / 100, terminal_g / 100
    pv, f = 0.0, fcf0
    for t in range(1, years + 1):
        f *= (1 + g)
        pv += f / (1 + r) ** t
    tv = f * (1 + tg) / (r - tg)
    pv += tv / (1 + r) ** years
    return (pv - net_debt) / shares


def reverse_dcf_growth(price: float, fcf0: float, years: int, terminal_g: float, discount: float,
                       net_debt: float, shares: float) -> Optional[float]:
    """Stage-1 growth (%) the current price implies. Bisection on [-20%, 80%]."""
    if fcf0 <= 0 or price <= 0:
        return None
    lo, hi = -20.0, 80.0
    f = lambda g: (dcf_per_share(fcf0, g, years, terminal_g, discount, net_debt, shares) or 0) - price
    if f(lo) > 0:
        return lo
    if f(hi) < 0:
        return None  # implies >80% growth — flag as extreme
    for _ in range(80):
        mid = (lo + hi) / 2
        if f(mid) > 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def graham_number(eps: Optional[float], bvps: Optional[float]) -> Optional[float]:
    if not eps or not bvps or eps <= 0 or bvps <= 0:
        return None
    return math.sqrt(22.5 * eps * bvps)


def graham_formula(eps: Optional[float], growth: Optional[float], aaa_yield: float) -> Optional[float]:
    """Graham's revised formula V = EPS × (8.5 + 2g) × 4.4 / Y, with g capped at 15% to stay conservative."""
    if not eps or eps <= 0 or growth is None:
        return None
    g = max(0.0, min(growth, 15.0))
    return eps * (8.5 + 2 * g) * 4.4 / aaa_yield


def epv_per_share(ebit_norm: float, tax: float, wacc: float, cash: float, debt: float, shares: float) -> Optional[float]:
    """Earnings power value: no-growth value of normalised after-tax operating earnings."""
    if ebit_norm <= 0 or shares <= 0:
        return None
    return (ebit_norm * (1 - tax / 100) / (wacc / 100) + cash - debt) / shares


def value_company(c: CompanyData, m: dict) -> dict:
    price = m.get("price")
    shares = m.get("shares_cr") or 0
    a = c.annual
    out: dict = {"methods": [], "assumptions": {}, "warnings": []}
    if not a or not shares:
        out["warnings"].append("Insufficient data for valuation.")
        return out

    discount = settings.risk_free_rate + settings.equity_risk_premium + (1.5 if m.get("mcap_bucket") == "Small cap" else 0)
    tg = settings.terminal_growth
    out["assumptions"] = {
        "discount_rate_pct": round(discount, 2),
        "discount_rate_basis": f"risk-free {settings.risk_free_rate}% + ERP {settings.equity_risk_premium}%"
                               + (" + 1.5% small-cap premium" if m.get("mcap_bucket") == "Small cap" else ""),
        "terminal_growth_pct": tg, "tax_rate_pct": settings.tax_rate, "aaa_yield_pct": settings.aaa_yield,
        "stage1_years": 10,
    }
    if c.is_financial:
        out["warnings"].append("Cash-flow DCF and EV/EBITDA don't apply to lenders. Use P/B vs ROE, and residual-income "
                               "models with NIM/GNPA/credit-cost data (not in this dataset).")
        roe = m.get("roe_avg_5")
        bvps = m.get("bvps")
        if roe and bvps:
            # Justified P/B = (ROE - g) / (r - g)
            jpb = (roe - tg) / (discount - tg) if discount > tg else None
            if jpb and jpb > 0:
                out["methods"].append({"method": "Justified P/B (ROE-based)", "value": round(jpb * bvps, 2),
                                       "detail": f"(ROE {roe:.1f}% − g {tg}%) / (r {discount:.1f}% − g {tg}%) = {jpb:.2f}× book"})
    else:
        # Normalised FCF = median of last 3 known FCFs (smooths lumpy capex)
        fcfs = [x for x in (m.get("fcf_series") or [])[-3:] if x is not None]
        fcf0 = sorted(fcfs)[len(fcfs) // 2] if fcfs else None
        hist_g = m.get("profit_cagr_5") or m.get("rev_cagr_5")
        if fcf0 and fcf0 > 0 and hist_g is not None:
            # Conservative stage-1 growth: 75% of 5y history, capped at 18%, floored at terminal.
            g1 = max(tg, min(18.0, 0.75 * hist_g))
            v = dcf_per_share(fcf0, g1, 10, tg, discount, m.get("net_debt", 0), shares)
            if v:
                out["methods"].append({"method": "DCF (FCF, 2-stage)", "value": round(v, 2),
                                       "detail": f"Normalised FCF ₹{fcf0:,.0f} cr, {g1:.1f}% for 10y, then {tg}%"})
                out["assumptions"]["dcf_stage1_growth_pct"] = round(g1, 2)
            if price:
                ig = reverse_dcf_growth(price, fcf0, 10, tg, discount, m.get("net_debt", 0), shares)
                out["reverse_dcf_implied_growth_pct"] = round(ig, 2) if ig is not None else None
                if ig is None:
                    out["warnings"].append("Price implies >80% annual FCF growth for 10 years. That is extreme.")
        else:
            out["warnings"].append("DCF skipped: free cash flow is negative or unavailable. Cash-burning firms "
                                   "need scenario-based valuation.")
        ebit_hist = [r.pbt + r.interest - r.other_income for r in a[-5:]]
        if ebit_hist:
            ebit_norm = sorted(ebit_hist)[len(ebit_hist) // 2]
            last = a[-1]
            v = epv_per_share(ebit_norm, settings.tax_rate, discount, last.cash, last.total_debt, shares)
            if v:
                out["methods"].append({"method": "Earnings power value (no growth)", "value": round(v, 2),
                                       "detail": f"Median 5y EBIT ₹{ebit_norm:,.0f} cr × (1−tax) / {discount:.1f}%"})

    gn = graham_number(m.get("eps_ttm"), m.get("bvps"))
    if gn:
        out["methods"].append({"method": "Graham number", "value": round(gn, 2), "detail": "√(22.5 × EPS × BVPS)"})
    gf = graham_formula(m.get("eps_ttm"), m.get("profit_cagr_5"), settings.aaa_yield)
    if gf:
        out["methods"].append({"method": "Graham formula (revised)", "value": round(gf, 2),
                               "detail": f"EPS × (8.5 + 2g) × 4.4 / {settings.aaa_yield}; g capped at 15%"})
    if m.get("pe_hist_median") and m.get("eps_ttm") and m["eps_ttm"] > 0:
        out["methods"].append({"method": "Historical median P/E × TTM EPS", "value": round(m["pe_hist_median"] * m["eps_ttm"], 2),
                               "detail": f"Median year-end P/E {m['pe_hist_median']:.1f}× (relative, not intrinsic)"})

    vals = sorted(x["value"] for x in out["methods"] if x["value"] and x["value"] > 0)
    if vals:
        out["intrinsic_low"] = vals[0]
        out["intrinsic_base"] = vals[len(vals) // 2]
        out["intrinsic_high"] = vals[-1]
        if price:
            out["margin_of_safety_pct"] = round((out["intrinsic_base"] - price) / out["intrinsic_base"] * 100, 1)
            out["upside_to_base_pct"] = round((out["intrinsic_base"] / price - 1) * 100, 1)
        spread = vals[-1] / vals[0] if vals[0] > 0 else None
        if spread and spread > 3:
            out["warnings"].append(f"Valuation methods disagree widely ({spread:.1f}× spread). Treat the range, "
                                   "not the midpoint, as the answer.")
    return out
