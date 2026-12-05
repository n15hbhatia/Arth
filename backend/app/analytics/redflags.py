"""Accounting, governance and financial-health red flags, each with the evidence that triggered it."""
from __future__ import annotations

from app.models import CompanyData


def detect(c: CompanyData, m: dict) -> list[dict]:
    f: list[dict] = []

    def flag(severity: str, category: str, title: str, evidence: str):
        f.append({"severity": severity, "category": category, "title": title, "evidence": evidence})

    cc = m.get("cash_conversion_5")
    if cc is not None and cc < 0.7 and not c.is_financial:
        flag("high" if cc < 0.5 else "medium", "Earnings quality", "Profits not converting to cash",
             f"5-year operating cash flow is only {cc:.0%} of reported net profit.")
    rd = [x for x in (m.get("receivable_days") or []) if x is not None]
    if len(rd) >= 4 and rd[-1] > rd[-4] * 1.3 and rd[-1] > 60:
        flag("medium", "Earnings quality", "Receivable days rising",
             f"Receivable days went from {rd[-4]:.0f} to {rd[-1]:.0f} over 3 years. Sales may be pushed through credit.")
    if (m.get("pledged") or 0) >= 10:
        flag("high", "Governance", "Promoter shares pledged", f"{m['pledged']:.1f}% of promoter holding is pledged.")
    elif (m.get("pledged") or 0) > 0:
        flag("medium", "Governance", "Some promoter pledge", f"{m['pledged']:.1f}% of promoter holding is pledged.")
    if (m.get("promoter_change") or 0) <= -3:
        flag("medium", "Governance", "Promoter stake falling",
             f"Promoter holding fell {abs(m['promoter_change']):.1f} pp ({m.get('shareholding_period')}).")
    if (m.get("share_cagr_5") or 0) > 3:
        flag("medium", "Dilution", "Ongoing equity dilution", f"Share count growing {m['share_cagr_5']:.1f}%/yr over 5 years.")
    if not c.is_financial:
        ic = m.get("interest_coverage")
        if ic is not None and ic < 3:
            flag("high" if ic < 1.5 else "medium", "Leverage", "Weak interest coverage", f"EBIT covers interest only {ic:.1f}×.")
        de = m.get("de")
        if de is not None and de > 1:
            flag("high" if de > 2 else "medium", "Leverage", "High debt-to-equity", f"D/E is {de:.2f}.")
        fcf = [x for x in (m.get("fcf_series") or [])[-5:] if x is not None]
        if len(fcf) >= 4 and sum(1 for x in fcf if x < 0) >= 3:
            flag("medium", "Cash flow", "Persistent negative free cash flow",
                 f"FCF negative in {sum(1 for x in fcf if x < 0)} of the last {len(fcf)} years.")
    ois = m.get("other_income_share")
    if ois is not None and ois > 0.25:
        flag("medium", "Earnings quality", "High reliance on other income", f"Other income is {ois:.0%} of pre-tax profit.")
    if (m.get("opm_cv") or 0) > 0.25:
        flag("low", "Cyclicality", "Volatile margins", f"Operating margin coefficient of variation is {m['opm_cv']:.2f}.")
    if (m.get("loss_years") or 0) >= 2:
        flag("medium", "Consistency", "Multiple loss-making years", f"{m['loss_years']} loss years in the record.")
    if m.get("opm_trend") is not None and m["opm_trend"] < -0.7:
        flag("medium", "Deterioration", "Operating margins trending down",
             f"Margins falling about {abs(m['opm_trend']):.1f} pp per year over the last 6 years.")
    if m.get("roce_trend") is not None and m["roce_trend"] < -1.5 and not c.is_financial:
        flag("medium", "Deterioration", "ROCE declining", f"ROCE falling about {abs(m['roce_trend']):.1f} pp per year.")
    q = c.quarterly
    if len(q) >= 5 and q[-1].sales < q[-5].sales * 0.95:
        flag("medium", "Deterioration", "Sales down year-on-year in the latest quarter",
             f"{q[-1].period} sales ₹{q[-1].sales:,.0f} cr vs ₹{q[-5].sales:,.0f} cr a year earlier.")
    return f
