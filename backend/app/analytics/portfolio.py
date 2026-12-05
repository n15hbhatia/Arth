"""Portfolio analytics: allocation, concentration, look-through overlap, risk, and thesis-vs-volatility checks."""
from __future__ import annotations

from collections import defaultdict
from typing import Optional

import numpy as np

from app.analytics.ratios import compute_metrics
from app.analytics.redflags import detect
from app.data.registry import DataRegistry
from app.models import Holding


def analyze_portfolio(holdings: list[Holding], reg: DataRegistry) -> dict:
    rows, missing = [], []
    series: dict[str, np.ndarray] = {}
    sector_exp, mcap_exp, asset_exp = defaultdict(float), defaultdict(float), defaultdict(float)
    look_through: dict[str, dict] = defaultdict(lambda: {"direct": 0.0, "via_funds": 0.0, "funds": []})
    synthetic = False

    priced = []
    for h in holdings:
        if h.kind == "stock":
            c = reg.get_company(h.identifier)
            if not c or not c.price:
                missing.append(h.identifier)
                continue
            synthetic |= any(s.freshness.value == "synthetic" for s in c.sources)
            m = compute_metrics(c)
            price = c.price.value
            priced.append((h, price, c, m, None))
            if c.price_history:
                series[h.identifier] = np.array([b.c for b in c.price_history[-252:]], float)
        else:
            f = reg.get_fund(h.identifier)
            if not f or not f.nav_history:
                missing.append(h.identifier)
                continue
            synthetic |= (f.source_id or "").startswith("demo")
            priced.append((h, f.nav_history[-1][1], None, None, f))
            if len(f.nav_history) >= 252:
                series[h.identifier] = np.array([v for _, v in f.nav_history[-252:]], float)

    total = sum(h.qty * p for h, p, *_ in priced)
    if total <= 0:
        return {"total_value": 0, "holdings": [], "missing": missing, "flags": ["No priced holdings."]}

    for h, price, c, m, f in priced:
        val = h.qty * price
        w = val / total
        cost = h.qty * h.avg_cost
        row = {"id": h.id, "kind": h.kind, "identifier": h.identifier, "name": c.name if c else f.name, "qty": h.qty,
               "avg_cost": h.avg_cost, "price": price, "value": round(val, 2), "weight": round(w * 100, 2),
               "unrealised": round(val - cost, 2), "unrealised_pct": round((val / cost - 1) * 100, 2) if cost else None}
        if c:
            asset_exp["Direct equity"] += w
            sector_exp[c.sector] += w
            mcap_exp[m.get("mcap_bucket") or "Unknown"] += w
            look_through[c.symbol]["direct"] += w
            look_through[c.symbol]["name"] = c.name
            row["sector"] = c.sector
            row["thesis_check"] = thesis_vs_price(c, m)
        else:
            asset_exp["Equity funds" if f.category not in ("Debt", "Liquid") else "Debt funds"] += w
            row["category"] = f.category
            for hh in f.holdings:
                sector_exp[hh.get("sector", "Diversified")] += w * hh["weight"]
                if hh["symbol"] != "OTHERS":
                    lt = look_through[hh["symbol"]]
                    lt["via_funds"] += w * hh["weight"]
                    lt["funds"].append(f.name)
                    lt["name"] = hh.get("name", hh["symbol"])
            mcap_exp[{"Small Cap": "Small cap", "Mid Cap": "Mid cap"}.get(f.category, "Large/multi cap (fund)")] += w
        rows.append(row)

    weights = np.array([r["weight"] / 100 for r in rows])
    hhi = float((weights ** 2).sum())
    flags, suggestions = [], []
    top = max(rows, key=lambda r: r["weight"])
    if top["weight"] > 20:
        flags.append(f"{top['name']} is {top['weight']:.1f}% of the portfolio. A single-position risk.")
    for s, w in sector_exp.items():
        if w > 0.35 and s != "Diversified":
            flags.append(f"Sector concentration: {s} is {w:.0%} of total exposure (including through funds).")
    dup = [{"symbol": k, "name": v.get("name"), "direct_pct": round(v["direct"] * 100, 2), "via_funds_pct": round(v["via_funds"] * 100, 2),
            "total_pct": round((v["direct"] + v["via_funds"]) * 100, 2), "funds": sorted(set(v["funds"]))}
           for k, v in look_through.items() if v["direct"] > 0 and v["via_funds"] > 0]
    for d in dup:
        flags.append(f"Duplicated exposure: {d['name']} held directly ({d['direct_pct']}%) and through {', '.join(d['funds'])} "
                     f"(+{d['via_funds_pct']}%).")
    if mcap_exp.get("Small cap", 0) > 0.4:
        flags.append(f"Small-cap exposure is {mcap_exp['Small cap']:.0%}. Expect deep drawdowns in risk-off markets.")
    fund_rows = [r for r in rows if r["kind"] == "fund"]
    if len(fund_rows) >= 2:
        pairs = []
        for i in range(len(fund_rows)):
            for j in range(i + 1, len(fund_rows)):
                from app.analytics.mutual_funds import overlap
                o = overlap(reg.get_fund(fund_rows[i]["identifier"]), reg.get_fund(fund_rows[j]["identifier"]))
                pairs.append({"a": fund_rows[i]["name"], "b": fund_rows[j]["name"], "overlap_pct": o["overlap_pct"]})
                if o["overlap_pct"] > 30:
                    flags.append(f"{fund_rows[i]['name']} and {fund_rows[j]['name']} overlap {o['overlap_pct']:.0f}%. "
                                 "The second fund adds little diversification.")
    else:
        pairs = []

    # Risk: correlation & volatility over the last year
    risk: dict = {}
    keys = [k for k in series if len(series[k]) == 252]
    if len(keys) >= 2:
        R = np.array([np.diff(series[k]) / series[k][:-1] for k in keys])
        corr = np.corrcoef(R)
        wmap = {r["identifier"]: r["weight"] / 100 for r in rows}
        w = np.array([wmap[k] for k in keys])
        w = w / w.sum()
        cov = np.cov(R) * 252
        risk["volatility_ann_pct"] = round(float(np.sqrt(w @ cov @ w)) * 100, 2)
        risk["correlation"] = {"labels": keys, "matrix": [[round(float(x), 2) for x in row] for row in corr]}
        port = (R.T @ w)
        nav = np.cumprod(1 + port)
        risk["return_1y_pct"] = round(float(nav[-1] - 1) * 100, 2)
        idx, _ = reg.get_index()
        if len(idx) >= 252:
            b = np.array([x.c for x in idx[-252:]])
            risk["benchmark_return_1y_pct"] = round(float(b[-1] / b[0] - 1) * 100, 2)
        risk["note"] = "Uses current weights applied to the last 252 trading days (backward-looking, ignores past rebalancing)."

    if not any(r["kind"] == "fund" and reg.get_fund(r["identifier"]).is_index for r in fund_rows):
        suggestions.append("Consider a low-cost index fund as the core. It sets a benchmark that every active pick must beat.")
    if top["weight"] > 20:
        suggestions.append("Cap single stocks at 10–15% unless you have very high, well-researched conviction.")
    if dup:
        suggestions.append("Where you hold a stock directly and through funds, count the combined exposure when sizing.")
    if asset_exp.get("Debt funds", 0) == 0:
        suggestions.append("The portfolio is 100% equity. Decide on an asset allocation (e.g. emergency fund + debt) suited to your goals and horizon.")

    return {
        "synthetic": synthetic, "total_value": round(total, 2), "total_cost": round(sum(h.qty * h.avg_cost for h, *_ in priced), 2),
        "holdings": rows, "missing": missing,
        "allocation": {"asset": {k: round(v * 100, 2) for k, v in asset_exp.items()},
                       "sector": {k: round(v * 100, 2) for k, v in sorted(sector_exp.items(), key=lambda x: -x[1])},
                       "mcap": {k: round(v * 100, 2) for k, v in mcap_exp.items()}},
        "concentration": {"hhi": round(hhi, 4), "effective_positions": round(1 / hhi, 1) if hhi else None,
                          "top_position": top["name"], "top_weight": top["weight"]},
        "duplicated_exposure": dup, "fund_overlap": pairs, "risk": risk, "flags": flags, "suggestions": suggestions,
        "disclosure": "Educational analysis of the holdings you entered. Not personalised advice.",
    }


def thesis_vs_price(c, m) -> dict:
    """Separates price weakness from business deterioration."""
    ph = c.price_history
    if len(ph) < 126:
        return {"status": "unknown", "detail": "Insufficient price history."}
    dd = (ph[-1].c / max(b.c for b in ph[-252:]) - 1) * 100
    flags = [f for f in detect(c, m) if f["category"] in ("Deterioration", "Earnings quality", "Governance")]
    if dd < -20 and not flags:
        return {"status": "price_only", "drawdown_pct": round(dd, 1),
                "detail": "The price is down >20% from its 52-week high, but no fundamental deterioration is flagged. That looks like volatility, not a broken thesis."}
    if flags:
        return {"status": "review", "drawdown_pct": round(dd, 1), "detail": "Fundamental warning(s): " + "; ".join(f["title"] for f in flags)}
    return {"status": "intact", "drawdown_pct": round(dd, 1), "detail": "No fundamental deterioration flagged."}
