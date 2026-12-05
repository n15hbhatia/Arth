"""Mutual fund analytics from NAV history + static disclosures."""
from __future__ import annotations

from datetime import date
from typing import Optional

import numpy as np

from app.models import Fund, PriceBar

TD = 252
CATEGORY_ER_CEILING = {"Index Fund": 0.3, "Large Cap": 0.9, "Flexi Cap": 0.9, "Mid Cap": 0.9, "Small Cap": 0.9,
                       "ELSS": 0.9, "Sectoral/Thematic": 1.0, "Debt": 0.6, "Liquid": 0.25, "Hybrid": 0.9}


def _arr(nav: list[tuple[date, float]]):
    return np.array([d.toordinal() for d, _ in nav]), np.array([v for _, v in nav], float)


def cagr_from(navs: np.ndarray, days: int) -> Optional[float]:
    if len(navs) <= days:
        return None
    return ((navs[-1] / navs[-1 - days]) ** (TD / days) - 1) * 100


def max_drawdown(navs: np.ndarray) -> float:
    peak = np.maximum.accumulate(navs)
    return float(((navs - peak) / peak).min() * 100)


def rolling_cagr(navs: np.ndarray, window: int) -> np.ndarray:
    if len(navs) <= window:
        return np.array([])
    return ((navs[window:] / navs[:-window]) ** (TD / window) - 1) * 100


def analyze_fund(f: Fund, benchmark: Optional[list[PriceBar]] = None, rf: float = 6.5) -> dict:
    out: dict = {"scheme_code": f.scheme_code, "name": f.name, "amc": f.amc, "category": f.category, "plan": f.plan,
                 "option": f.option, "benchmark": f.benchmark, "expense_ratio": f.expense_ratio, "aum_cr": f.aum_cr,
                 "manager": f.manager, "manager_since": f.manager_since, "turnover": f.turnover, "is_index": f.is_index,
                 "holdings": f.holdings, "source_id": f.source_id, "flags": [], "suitability": []}
    if len(f.nav_history) < 2:
        out["available"] = False
        out["flags"].append("Only the latest NAV is available. History must be backfilled (AMFI history allows ≤90 days per request).")
        out["latest_nav"] = f.nav_history[-1] if f.nav_history else None
        return out
    _, nav = _arr(f.nav_history)
    rets = np.diff(nav) / nav[:-1]
    out["available"] = True
    out["latest_nav"] = [str(f.nav_history[-1][0]), f.nav_history[-1][1]]
    out["history_days"] = len(nav)
    out["return_1y"] = cagr_from(nav, TD)
    out["return_3y_cagr"] = cagr_from(nav, TD * 3)
    out["return_5y_cagr"] = cagr_from(nav, TD * 5)
    sd = float(rets.std() * np.sqrt(TD) * 100)
    out["std_dev_ann"] = sd
    ann_ret = float((nav[-1] / nav[0]) ** (TD / len(rets)) - 1) * 100
    out["return_full_period_cagr"] = ann_ret
    out["sharpe"] = (ann_ret - rf) / sd if sd else None
    down = rets[rets < 0]
    dd = float(np.sqrt((down ** 2).mean()) * np.sqrt(TD) * 100) if len(down) else None
    out["sortino"] = (ann_ret - rf) / dd if dd else None
    out["max_drawdown"] = max_drawdown(nav)
    roll = rolling_cagr(nav, TD)
    if len(roll):
        out["rolling_1y"] = {"min": float(roll.min()), "median": float(np.median(roll)), "max": float(roll.max()),
                             "pct_negative": float((roll < 0).mean() * 100)}
    out["nav_series"] = [{"d": str(d), "nav": v} for d, v in f.nav_history[::5]]

    if benchmark and len(benchmark) >= len(nav):
        b = np.array([x.c for x in benchmark[-len(nav):]], float)
        br = np.diff(b) / b[:-1]
        cov = np.cov(rets, br)
        beta = float(cov[0, 1] / cov[1, 1]) if cov[1, 1] else None
        out["beta"] = beta
        b_ann = float((b[-1] / b[0]) ** (TD / len(br)) - 1) * 100
        out["benchmark_cagr"] = b_ann
        if beta is not None:
            out["alpha_ann"] = ann_ret - (rf + beta * (b_ann - rf))     # Jensen's alpha
        te = float((rets - br).std() * np.sqrt(TD) * 100)
        out["tracking_error"] = te
        out["information_ratio"] = (ann_ret - b_ann) / te if te else None
        broll = rolling_cagr(b, TD)
        if len(roll) and len(broll) == len(roll):
            out["rolling_beat_benchmark_pct"] = float((roll > broll).mean() * 100)
        out["benchmark_series"] = [{"d": str(benchmark[-len(nav):][i].d), "v": float(b[i] / b[0] * nav[0])} for i in range(0, len(b), 5)]

    # ---- flags ----
    ceil = CATEGORY_ER_CEILING.get(f.category)
    if f.expense_ratio is not None and ceil and f.expense_ratio > ceil:
        out["flags"].append(f"High expense ratio for {f.category}: {f.expense_ratio:.2f}% vs a ~{ceil:.2f}% reference ceiling.")
    if f.plan == "regular":
        out["flags"].append("Regular plan: it includes distributor commission. The direct plan of the same scheme costs less.")
    if f.option == "idcw":
        out["flags"].append("IDCW option: payouts come from your own capital/gains and are taxed at slab rate. Growth option usually suits long-term compounding.")
    named = [h for h in f.holdings if h.get("symbol") != "OTHERS"]
    top5 = sum(sorted((h["weight"] for h in named), reverse=True)[:5])
    out["top5_weight"] = top5 * 100
    if top5 > 0.45 and not f.is_index:
        out["flags"].append(f"Concentrated: top 5 holdings are {top5:.0%} of the portfolio.")
    if out.get("rolling_beat_benchmark_pct") is not None and out["rolling_beat_benchmark_pct"] < 40 and not f.is_index:
        out["flags"].append(f"Beat its benchmark in only {out['rolling_beat_benchmark_pct']:.0f}% of rolling 1-year periods.")
    if f.is_index and out.get("tracking_error") is not None and out["tracking_error"] > 1.0:
        out["flags"].append(f"Tracking error {out['tracking_error']:.2f}% is high for an index fund.")
    if f.manager_since and date.today().year - f.manager_since < 3 and not f.is_index:
        out["flags"].append(f"Current manager since {f.manager_since}. Most of the track record may belong to someone else.")
    if (f.turnover or 0) > 50:
        out["flags"].append(f"High portfolio turnover ({f.turnover:.0f}%). Watch for style drift and hidden costs.")

    # ---- suitability (educational) ----
    if f.is_index:
        out["suitability"].append("Low-cost core holding for long-term SIPs (Bogle's default).")
    if f.category in ("Small Cap", "Sectoral/Thematic", "Mid Cap"):
        out["suitability"].append("High volatility: better suited to staggered SIPs over 7+ years than to a lump sum.")
    if f.category in ("Large Cap", "Flexi Cap", "Index Fund", "ELSS") and (out.get("max_drawdown") or -100) > -35:
        out["suitability"].append("Lump sums can be considered with a 5+ year horizon. Staggering over 3–6 months reduces timing risk.")
    if f.category == "ELSS":
        out["suitability"].append("3-year lock-in. Tax benefit applies only under the old tax regime.")
    out["note"] = "Never pick a fund on 1-year return alone. Rolling returns and consistency matter more."
    return out


def overlap(a: Fund, b: Fund) -> dict:
    wa = {h["symbol"]: h["weight"] for h in a.holdings if h.get("symbol") != "OTHERS"}
    wb = {h["symbol"]: h["weight"] for h in b.holdings if h.get("symbol") != "OTHERS"}
    common = sorted(set(wa) & set(wb))
    ov = sum(min(wa[s], wb[s]) for s in common)
    return {"funds": [a.scheme_code, b.scheme_code], "overlap_pct": round(ov * 100, 2),
            "common": [{"symbol": s, "weight_a": wa[s], "weight_b": wb[s]} for s in common],
            "note": "Overlap = Σ min(weight in A, weight in B) over itemised holdings."}
