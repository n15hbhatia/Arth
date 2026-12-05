"""Financial ratios and growth metrics. Pure functions; None means 'not computable from available data'."""
from __future__ import annotations

import math
from statistics import mean, pstdev
from typing import Optional, Sequence

from app.config import settings
from app.models import CompanyData


def cagr(start: Optional[float], end: Optional[float], years: float) -> Optional[float]:
    """Compound annual growth rate in %. None when undefined (non-positive endpoints or years<=0)."""
    if start is None or end is None or years <= 0 or start <= 0 or end <= 0:
        return None
    return ((end / start) ** (1 / years) - 1) * 100


def safe_div(a: Optional[float], b: Optional[float]) -> Optional[float]:
    if a is None or b is None or b == 0:
        return None
    return a / b


def series_cagr(values: Sequence[float], years: int) -> Optional[float]:
    if len(values) < years + 1:
        return None
    return cagr(values[-(years + 1)], values[-1], years)


def coeff_variation(values: Sequence[float]) -> Optional[float]:
    vals = [v for v in values if v is not None]
    if len(vals) < 3:
        return None
    m = mean(vals)
    return None if m == 0 else pstdev(vals) / abs(m)


def slope(values: Sequence[Optional[float]]) -> Optional[float]:
    """OLS slope per period."""
    pts = [(i, v) for i, v in enumerate(values) if v is not None]
    if len(pts) < 3:
        return None
    xs, ys = zip(*pts)
    mx, my = mean(xs), mean(ys)
    den = sum((x - mx) ** 2 for x in xs)
    return None if den == 0 else sum((x - mx) * (y - my) for x, y in pts) / den


def mcap_bucket(mcap_cr: Optional[float]) -> Optional[str]:
    if mcap_cr is None:
        return None
    if mcap_cr >= settings.largecap_min_cr:
        return "Large cap"
    if mcap_cr >= settings.midcap_min_cr:
        return "Mid cap"
    return "Small cap"


def compute_metrics(c: CompanyData) -> dict:
    a = c.annual
    m: dict = {"years_available": len(a), "is_financial": c.is_financial}
    if not a:
        return m
    sales = [r.sales for r in a]
    np_ = [r.net_profit for r in a]
    ebitda = [r.operating_profit for r in a]
    last = a[-1]
    m["latest_year"] = last.year

    for y in (3, 5, 10):
        m[f"rev_cagr_{y}"] = series_cagr(sales, y)
        m[f"profit_cagr_{y}"] = series_cagr(np_, y)
        m[f"ebitda_cagr_{y}"] = series_cagr(ebitda, y)

    opm = [safe_div(r.operating_profit, r.sales) for r in a]
    opm = [x * 100 if x is not None else None for x in opm]
    m["opm_series"] = opm
    m["opm_latest"] = opm[-1]
    m["opm_avg_5"] = mean([x for x in opm[-5:] if x is not None]) if any(x is not None for x in opm[-5:]) else None
    m["opm_cv"] = coeff_variation([x for x in opm if x is not None])
    m["opm_trend"] = slope(opm[-6:])

    # ROCE = EBIT / average capital employed (equity + debt). ROE = PAT / average equity.
    roce, roe = [], []
    for i, r in enumerate(a):
        ebit = r.pbt + r.interest
        ce = r.equity + r.total_debt
        pce = (a[i - 1].equity + a[i - 1].total_debt) if i else ce
        roce.append(safe_div(ebit, (ce + pce) / 2))
        pe = a[i - 1].equity if i else r.equity
        roe.append(safe_div(r.net_profit, (r.equity + pe) / 2))
    roce = [x * 100 if x is not None else None for x in roce]
    roe = [x * 100 if x is not None else None for x in roe]
    m["roce_series"], m["roe_series"] = roce, roe
    m["roce_latest"], m["roe_latest"] = roce[-1], roe[-1]
    m["roce_avg_5"] = mean([x for x in roce[-5:] if x is not None]) if roce else None
    m["roe_avg_5"] = mean([x for x in roe[-5:] if x is not None]) if roe else None
    m["roce_trend"] = slope(roce[-5:])
    m["roe_trend"] = slope(roe[-5:])

    m["de"] = safe_div(last.total_debt, last.equity)
    m["net_debt"] = last.total_debt - last.cash
    m["net_cash"] = last.cash > last.total_debt
    m["interest_coverage"] = safe_div(last.pbt + last.interest, last.interest) if last.interest > 0 else None
    m["current_ratio"] = safe_div(last.current_assets, last.current_liabilities)

    fcf = [(r.cfo - r.capex) if (r.cfo is not None and r.capex is not None) else None for r in a]
    m["fcf_series"] = fcf
    m["fcf_latest"] = fcf[-1]
    known = [x for x in fcf if x is not None]
    m["fcf_positive_ratio"] = (sum(1 for x in known if x > 0) / len(known)) if known else None
    cfo5 = [r.cfo for r in a[-5:] if r.cfo is not None]
    m["cash_conversion_5"] = (sum(cfo5) / sum(r.net_profit for r in a[-5:])) if len(cfo5) == len(a[-5:]) and sum(r.net_profit for r in a[-5:]) > 0 else None

    m["receivable_days"] = [safe_div(r.receivables, r.sales) * 365 if r.receivables is not None and r.sales else None for r in a]
    m["inventory_days"] = [safe_div(r.inventory, r.sales) * 365 if r.inventory is not None and r.sales else None for r in a]
    m["working_capital_latest"] = (last.current_assets - last.current_liabilities) if last.current_assets is not None and last.current_liabilities is not None else None

    growth = [((np_[i] / np_[i - 1]) - 1) * 100 if np_[i - 1] > 0 else None for i in range(1, len(np_))]
    m["profit_growth_series"] = growth
    m["profit_up_years_ratio"] = (sum(1 for g in growth if g is not None and g > 0) / len(growth)) if growth else None
    m["loss_years"] = sum(1 for x in np_ if x <= 0)
    m["profit_cv"] = coeff_variation(np_[-6:])
    m["other_income_share"] = safe_div(last.other_income, last.pbt) if last.pbt > 0 else None

    m["share_cagr_5"] = series_cagr([r.shares_cr for r in a], 5) if all(r.shares_cr for r in a[-6:]) else None
    if c.shareholding:
        m["promoter_latest"] = c.shareholding[-1].promoter
        m["promoter_change"] = c.shareholding[-1].promoter - c.shareholding[0].promoter
        m["pledged"] = c.shareholding[-1].pledged
        m["fii_dii_change"] = (c.shareholding[-1].fii + c.shareholding[-1].dii) - (c.shareholding[0].fii + c.shareholding[0].dii)
        m["shareholding_period"] = f"{c.shareholding[0].period} → {c.shareholding[-1].period}"

    # ----- Valuation -----
    price = c.price.value if c.price else None
    m["price"] = price
    m["price_freshness"] = c.price.freshness.value if c.price and c.price.freshness else None
    # Earnings basis: TTM from the last 4 quarters if available, else latest fiscal year.
    if len(c.quarterly) >= 4:
        ttm_np = sum(q.net_profit for q in c.quarterly[-4:])
        ttm_sales = sum(q.sales for q in c.quarterly[-4:])
        ttm_ebitda = sum(q.operating_profit for q in c.quarterly[-4:])
        m["earnings_basis"] = f"TTM to {c.quarterly[-1].period}"
    else:
        ttm_np, ttm_sales, ttm_ebitda = last.net_profit, last.sales, last.operating_profit
        m["earnings_basis"] = last.year
    m["ttm_net_profit"], m["ttm_sales"] = ttm_np, ttm_sales
    shares = last.shares_cr
    m["shares_cr"] = shares
    if price and shares:
        mcap = price * shares
        m["mcap_cr"] = mcap
        m["mcap_bucket"] = mcap_bucket(mcap)
        ev = mcap + last.total_debt - last.cash
        m["ev_cr"] = ev
        eps = safe_div(ttm_np, shares)
        m["eps_ttm"] = eps
        m["bvps"] = safe_div(last.equity, shares)
        m["pe"] = safe_div(mcap, ttm_np) if ttm_np > 0 else None
        m["pb"] = safe_div(mcap, last.equity) if last.equity > 0 else None
        m["ps"] = safe_div(mcap, ttm_sales)
        m["ev_ebitda"] = safe_div(ev, ttm_ebitda) if ttm_ebitda > 0 and not c.is_financial else None
        m["fcf_yield"] = safe_div(m["fcf_latest"], mcap) * 100 if m["fcf_latest"] is not None else None
        g = m.get("profit_cagr_5") or m.get("profit_cagr_3")
        m["peg"] = safe_div(m["pe"], g) if m["pe"] and g and g > 0 else None
        m["div_yield"] = safe_div(last.dividend, mcap) * 100 if last.dividend is not None else None
        # Historical P/E range using year-end price approximations from price history
        m.update(_historical_pe(c))
    return m


def _historical_pe(c: CompanyData) -> dict:
    """P/E at each fiscal year-end where both a price and earnings exist."""
    if not c.price_history:
        return {}
    by_year = {}
    for r in c.annual:
        try:
            y = int(r.year.replace("FY", ""))
        except ValueError:
            continue
        bars = [b for b in c.price_history if b.d.year == y and b.d.month == 3]
        if bars and r.net_profit > 0 and r.shares_cr:
            by_year[r.year] = bars[-1].c / (r.net_profit / r.shares_cr)
    if len(by_year) < 2:
        return {"pe_history": by_year}
    vals = list(by_year.values())
    return {"pe_history": by_year, "pe_hist_median": sorted(vals)[len(vals) // 2], "pe_hist_min": min(vals),
            "pe_hist_max": max(vals)}


def round_metrics(m: dict, nd: int = 2) -> dict:
    def r(v):
        if isinstance(v, float):
            return None if math.isnan(v) or math.isinf(v) else round(v, nd)
        if isinstance(v, list):
            return [r(x) for x in v]
        if isinstance(v, dict):
            return {k: r(x) for k, x in v.items()}
        return v
    return {k: r(v) for k, v in m.items()}
