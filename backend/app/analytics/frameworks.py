"""Investor framework scoring.

Each framework is a transparent rule set inspired by the investor's publicly documented
philosophy. These are Arth's interpretations — not the investors' own models — and every
point awarded or withheld is listed in `reasons`. A framework returns N/A (score=None)
when it does not fit the company or when its inputs are missing. Scores are never padded.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

from app.models import CompanyData, MacroSnapshot

CONSUMER_SECTORS = {"Consumer", "Retail", "FMCG"}
RATE_SENSITIVE = {"Financials", "Auto", "Utilities & Power", "Real Estate", "Capital Goods"}
EXPORT_SENSITIVE = {"Technology", "Healthcare", "Chemicals"}


@dataclass
class Score:
    investor: str
    lens: str
    max_points: float = 10.0
    points: float = 0.0
    possible: float = 0.0
    reasons: list[str] = field(default_factory=list)
    na_reason: Optional[str] = None
    sub_scores: dict = field(default_factory=dict)
    caveat: Optional[str] = None

    def add(self, cond: Optional[bool], pts: float, yes: str, no: str, missing: str | None = None):
        """Award pts if cond is True. cond None → input missing; the criterion is excluded from the denominator."""
        if cond is None:
            self.reasons.append(f"– {missing or 'Input unavailable'} (criterion skipped)")
            return
        self.possible += pts
        if cond:
            self.points += pts
            self.reasons.append(f"✓ {yes} (+{pts:g})")
        else:
            self.reasons.append(f"✗ {no} (0/{pts:g})")

    def result(self, min_coverage: float = 0.6) -> dict:
        score = None
        if self.na_reason is None:
            if self.possible < self.max_points * min_coverage:
                self.na_reason = (f"Only {self.possible:g}/{self.max_points:g} points' worth of criteria could be "
                                  "evaluated with available data.")
            else:
                score = round(self.points / self.possible * 10, 1)
        return {"investor": self.investor, "lens": self.lens, "score": score, "applicable": score is not None,
                "na_reason": self.na_reason, "reasons": self.reasons, "sub_scores": self.sub_scores,
                "caveat": self.caveat}


def _gt(v, x):
    return None if v is None else v > x


def _lt(v, x):
    return None if v is None else v < x


def buffett(c: CompanyData, m: dict, t: dict, macro) -> dict:
    s = Score("Warren Buffett", "Business quality, moat proxies, predictable cash flow")
    if c.is_financial:
        s.add(_gt(m.get("roe_avg_5"), 15), 4, f"5y avg ROE {m.get('roe_avg_5'):.1f}% > 15%" if m.get("roe_avg_5") else "",
              "5y avg ROE ≤ 15%", "ROE unavailable")
        s.add(_lt(m.get("profit_cv"), 0.35), 3, "Stable earnings", "Volatile earnings", "Earnings history too short")
        s.add(None, 3, "", "", "Asset quality (GNPA, credit cost) not in dataset")
        s.caveat = "Bank quality needs asset-quality and deposit-franchise data. This score is partial."
        return s.result(0.6)
    roce = m.get("roce_avg_5")
    s.add(_gt(roce, 15), 2, f"5y avg ROCE {roce:.1f}% > 15%" if roce else "", f"5y avg ROCE {roce:.1f}% ≤ 15%" if roce else "", "ROCE unavailable")
    s.add(_gt(m.get("roe_avg_5"), 15), 1.5, "5y avg ROE > 15%", "5y avg ROE ≤ 15%", "ROE unavailable")
    s.add(_lt(m.get("de"), 0.5), 1.5, f"Low leverage (D/E {m.get('de'):.2f})" if m.get("de") is not None else "",
          f"D/E {m.get('de'):.2f} ≥ 0.5" if m.get("de") is not None else "", "Debt data unavailable")
    fr = m.get("fcf_positive_ratio")
    s.add(None if fr is None else fr >= 0.8, 2, f"FCF positive in {fr:.0%} of years" if fr is not None else "",
          f"FCF positive in only {fr:.0%} of years" if fr is not None else "", "FCF history unavailable")
    pu = m.get("profit_up_years_ratio")
    s.add(None if pu is None else pu >= 0.7, 1.5, f"Profit grew in {pu:.0%} of years" if pu is not None else "",
          f"Profit grew in only {pu:.0%} of years" if pu is not None else "", "Profit history too short")
    s.add(_lt(m.get("opm_cv"), 0.15), 1.5, "Stable operating margins (pricing-power proxy)",
          "Operating margins fluctuate (weak pricing power or cyclicality)", "Margin history too short")
    s.caveat = "Moat and management quality are judged qualitatively. Quantitative proxies only."
    return s.result()


def simons(c, m, t, macro) -> dict:
    s = Score("Jim Simons", "Quantitative signals: momentum, trend, volatility, volume")
    if not t or not t.get("available"):
        s.na_reason = "Not enough price history for quantitative signals."
        return s.result()
    s.add(_gt(t.get("momentum_12_1_pct"), 0), 2.5, "Positive 12-1 month momentum", "Negative 12-1 month momentum", "<12 months of prices")
    s.add(None if t.get("sma200") is None else t["last_close"] > t["sma200"], 2, "Price above 200 DMA", "Price below 200 DMA", "200 DMA unavailable")
    s.add(_gt(t.get("relative_strength_3m_pct"), 0), 2, "Outperforming benchmark over 3 months", "Underperforming benchmark over 3 months", "Benchmark unavailable")
    s.add(_lt(t.get("volatility_ann_pct"), 35), 2, "Annualised volatility < 35%", "High volatility (≥35%)", "")
    s.add(_gt(t.get("volume_ratio_20_120"), 1.0), 1.5, "Rising volume participation", "Volume below 6-month average", "Volume data unavailable")
    s.caveat = ("Single-stock factor readings are not a backtested strategy. Patterns aren't causes. Validate with "
                "a backtest that includes costs and survivorship-bias controls before relying on them.")
    return s.result()


def lynch(c, m, t, macro) -> dict:
    s = Score("Peter Lynch", "Growth at a reasonable price (PEG)")
    if m.get("pe") is None:
        s.na_reason = "No positive earnings, so P/E and PEG are undefined."
        return s.result()
    peg = m.get("peg")
    if peg is None:
        s.add(None, 4, "", "", "PEG unavailable (no positive growth history)")
    else:
        s.points += 4 if peg < 1 else 2.5 if peg < 1.5 else 1 if peg < 2 else 0
        s.possible += 4
        s.reasons.append(f"{'✓' if peg < 1.5 else '✗'} PEG {peg:.2f} ({'<1 bargain' if peg < 1 else '1–1.5 fair' if peg < 1.5 else '1.5–2 full' if peg < 2 else '>2 expensive'})")
    g = m.get("profit_cagr_5")
    s.add(None if g is None else 15 <= g <= 35, 2, f"Profit CAGR {g:.1f}% in Lynch's 'fast grower' band" if g is not None else "",
          f"Profit CAGR {g:.1f}% outside 15–35% band" if g is not None else "", "5y profit growth unavailable")
    s.add(_gt(m.get("rev_cagr_5"), 12), 1.5, "Sales growing >12%/yr (growth is real, not just margin)", "Sales growth ≤12%/yr", "5y sales growth unavailable")
    s.add(_lt(m.get("de"), 0.6) if not c.is_financial else None, 1.5, "Balance sheet not stretched", "Leverage could derail growth", "N/A for lenders")
    s.add(None if m.get("fii_dii_change") is None else m["fii_dii_change"] < 8, 1,
          "Institutions not yet crowded in", "Institutional ownership already rising fast", "Shareholding data unavailable")
    return s.result()


def graham(c, m, t, macro) -> dict:
    s = Score("Benjamin Graham", "Defensive value and margin of safety", max_points=13)
    if c.is_financial:
        s.na_reason = "Graham's defensive criteria (current ratio, debt vs working capital) don't apply to banks."
        return s.result()
    a = c.annual
    s.add(None if not a else a[-1].sales > 1000, 1, "Adequate size (sales > ₹1,000 cr)", "Small company (Graham preferred size)", "")
    s.add(_gt(m.get("current_ratio"), 1.5), 1.5, f"Current ratio {m.get('current_ratio'):.2f} > 1.5" if m.get("current_ratio") else "",
          "Current ratio ≤ 1.5", "Current assets/liabilities not available")
    wc = m.get("working_capital_latest")
    s.add(None if wc is None or not a else a[-1].total_debt < wc, 1.5, "Debt < net working capital", "Debt exceeds net working capital", "Working capital unavailable")
    s.add(None if len(a) < 5 else m.get("loss_years", 1) == 0, 1.5, f"No loss years in {len(a)}y", "Has loss years", "<5 years of data")
    s.add(None if not a else all((r.dividend or 0) > 0 for r in a), 1, "Uninterrupted dividends", "Dividend record broken", "")
    g10 = m.get("profit_cagr_10") or m.get("profit_cagr_5")
    s.add(None if g10 is None else g10 > 3, 1, "Earnings grew over the decade", "Little long-run earnings growth", "")
    pe, pb = m.get("pe"), m.get("pb")
    s.add(None if pe is None or pb is None else pe * pb < 22.5, 3, f"P/E × P/B = {pe*pb:.1f} < 22.5" if pe and pb else "",
          f"P/E × P/B = {pe*pb:.1f} ≥ 22.5 (too expensive for Graham)" if pe and pb else "", "P/E or P/B unavailable")
    s.add(_gt(m.get("_mos"), 25), 2.5, f"Margin of safety {m.get('_mos')}% > 25%", f"Margin of safety {m.get('_mos')}% ≤ 25%", "Intrinsic value unavailable")
    return s.result()


def soros(c, m, t, macro: Optional[MacroSnapshot]) -> dict:
    s = Score("George Soros", "Macro positioning and reflexivity")
    if macro is None:
        s.na_reason = "No macro snapshot loaded (RBI/MOSPI data)."
        return s.result()
    if c.sector in RATE_SENSITIVE:
        s.add(None if not macro.repo_trend else macro.repo_trend == "easing", 3,
              f"Rate-sensitive sector in an easing cycle (repo {macro.repo_rate}%)", f"Rate-sensitive sector, policy is {macro.repo_trend}", "Rate trend unknown")
    else:
        s.reasons.append("– Sector has low direct rate sensitivity (criterion skipped)")
    if c.sector in EXPORT_SENSITIVE:
        s.add(None if macro.usd_inr is None else macro.usd_inr > 85, 2, "Weak rupee supports exporters' INR revenue", "Strong rupee pressures exporters", "")
    pe, med = m.get("pe"), m.get("pe_hist_median")
    s.add(None if pe is None or med is None else pe < med * 1.3, 3,
          "Valuation not at a reflexive extreme vs its own history", f"P/E {pe:.0f}× is far above its historical median {med:.0f}×. Expectations may be feeding on themselves." if pe and med else "",
          "Historical P/E unavailable")
    s.add(None if macro.fii_flow_month_cr is None else not (macro.fii_flow_month_cr < 0 and (m.get("fii_dii_change") or 0) > 5), 2,
          "No crowded foreign positioning against outflows", "Crowded institutional position while FIIs sell", "Flow data unavailable")
    s.caveat = "Macro reads are context, not timing signals. The macro snapshot's source and date are shown in Sources."
    return s.result(0.6)


def bogle(c, m, t, macro) -> dict:
    s = Score("John Bogle", "Case for owning this directly instead of a low-cost index fund")
    s.add(_gt(m.get("roce_avg_5") if not c.is_financial else m.get("roe_avg_5"), 18), 2.5, "Returns on capital well above market average", "Returns on capital not exceptional", "")
    s.add(_gt(m.get("_mos"), 0), 2.5, "Trading below estimated intrinsic value", "No valuation cushion vs an index", "No intrinsic value")
    s.add(_lt(t.get("volatility_ann_pct") if t else None, 30), 2, "Volatility near index levels", "Much more volatile than an index", "No price history")
    s.add(None if m.get("mcap_bucket") is None else m["mcap_bucket"] != "Small cap", 1.5, "Liquid, established company", "Small cap: higher idiosyncratic risk", "")
    s.add(_lt(m.get("_redflag_count"), 2), 1.5, "Few accounting/governance red flags", "Multiple red flags", "")
    s.caveat = "Bogle's default answer is the index fund. A high score here means only that the case for a single stock is stronger."
    return s.result()


def damani(c, m, t, macro) -> dict:
    s = Score("Radhakishan Damani", "Durable, cash-rich, consumer-facing business with patient conviction")
    if c.is_financial:
        s.na_reason = "This lens focuses on operating businesses with cash-rich balance sheets."
        return s.result()
    s.add(c.sector in CONSUMER_SECTORS, 2, "Consumer-facing business", "Not consumer-facing (the lens fits less well)")
    s.add(m.get("net_cash"), 2, "Net cash balance sheet", "Net debt on balance sheet")
    s.add(_gt(m.get("roce_avg_5"), 20), 2, "ROCE > 20% (strong operating economics)", "ROCE ≤ 20%", "")
    s.add(_gt(m.get("rev_cagr_10") or m.get("rev_cagr_5"), 12), 2, "Long record of steady growth", "Growth record modest", "")
    s.add(_gt(m.get("promoter_latest"), 50), 1, "Promoters own >50% (skin in the game)", "Promoter stake ≤50%", "Shareholding unavailable")
    s.add(_lt(m.get("opm_cv"), 0.15), 1, "Consistent margins", "Margins inconsistent", "")
    return s.result()


def jhunjhunwala(c, m, t, macro) -> dict:
    s = Score("Rakesh Jhunjhunwala", "Growth riding India's structural shifts")
    s.add(_gt(m.get("rev_cagr_5"), 15), 3, f"Sales CAGR {m.get('rev_cagr_5'):.1f}% > 15%" if m.get("rev_cagr_5") else "", "Sales growth ≤ 15%", "")
    s.add(_gt(m.get("profit_cagr_5"), 20), 2, "Profit CAGR > 20%", "Profit growth ≤ 20%", "")
    s.add(bool(c.tailwinds), 2, f"Structural tailwinds: {', '.join(c.tailwinds)}" if c.tailwinds else "", "No identified structural tailwind")
    s.add(_gt(m.get("roe_trend"), 0), 1.5, "ROE improving", "ROE flat or falling", "")
    s.add(None if m.get("promoter_change") is None else m["promoter_change"] > -2, 1.5, "Promoter stake stable or rising", "Promoters have been selling", "")
    s.caveat = "Tailwinds are listed from the company profile. Check that they show up in actual orders and earnings."
    return s.result()


def agrawal_qglp(c, m, t, macro) -> dict:
    s = Score("Raamdeo Agrawal", "QGLP: Quality, Growth, Longevity, Price")
    def band(v, lo, hi):
        if v is None:
            return None
        return max(0.0, min(2.5, (v - lo) / (hi - lo) * 2.5))
    q_in = m.get("roe_avg_5") if c.is_financial else m.get("roce_avg_5")
    q = band(q_in, 10, 30)
    g = band(m.get("profit_cagr_5"), 5, 25)
    lon_parts = [x for x in [
        None if m.get("opm_cv") is None else (1 if m["opm_cv"] < 0.15 else 0),
        None if m.get("profit_up_years_ratio") is None else (1 if m["profit_up_years_ratio"] >= 0.7 else 0),
        None if m.get("years_available", 0) < 8 else 0.5,
    ] if x is not None]
    lon = min(2.5, sum(lon_parts)) if lon_parts else None
    peg = m.get("peg")
    p = None if peg is None else (2.5 if peg < 1 else 1.8 if peg < 1.5 else 1.0 if peg < 2 else 0.3)
    for k, v, why in [("Quality", q, f"{'ROE' if c.is_financial else 'ROCE'} 5y avg {q_in:.1f}%" if q_in else "unavailable"),
                      ("Growth", g, f"Profit CAGR 5y {m.get('profit_cagr_5'):.1f}%" if m.get("profit_cagr_5") is not None else "unavailable"),
                      ("Longevity", lon, "margin stability, growth consistency, length of record"),
                      ("Price", p, f"PEG {peg:.2f}" if peg else "unavailable")]:
        s.sub_scores[k] = None if v is None else round(v * 4, 1)  # each out of 10
        if v is None:
            s.reasons.append(f"– {k}: {why} (skipped)")
        else:
            s.points += v
            s.possible += 2.5
            s.reasons.append(f"{'✓' if v >= 1.5 else '✗'} {k} {v*4:.1f}/10 ({why})")
    return s.result(0.74)


def kacholia(c, m, t, macro) -> dict:
    s = Score("Ashish Kacholia", "Emerging small/mid-cap with scalable execution")
    if m.get("mcap_bucket") == "Large cap":
        s.na_reason = "Large cap. This lens targets emerging small and mid-caps."
        return s.result()
    s.add(_gt(m.get("rev_cagr_3"), 20), 2, "Sales CAGR 3y > 20%", "Sales growth ≤ 20%", "")
    s.add(_gt(m.get("roce_trend"), 0) if not c.is_financial else None, 2, "ROCE rising (operating leverage)", "ROCE not improving", "N/A for lenders")
    a = c.annual
    capex_up = None
    if len(a) >= 4 and all(r.capex is not None for r in a[-4:]):
        capex_up = (a[-1].capex + a[-2].capex) > 1.3 * (a[-3].capex + a[-4].capex)
    s.add(capex_up, 2, "Capex stepping up (capacity expansion)", "No capacity expansion visible in capex", "Capex history unavailable")
    s.add(None if m.get("promoter_latest") is None else (m["promoter_latest"] > 50 and (m.get("pledged") or 0) == 0), 2,
          "High promoter ownership, no pledge", "Low promoter stake or pledged shares", "")
    s.add(_lt(m.get("share_cagr_5"), 2), 1, "Minimal equity dilution", "Meaningful dilution", "Share count history unavailable")
    s.add(_gt(m.get("cash_conversion_5"), 0.7), 1, "Profits convert to cash", "Weak cash conversion", "")
    s.caveat = "Check order book, client additions and liquidity (average traded value) in filings. Small caps can be illiquid."
    return s.result()


def kedia_smile(c, m, t, macro) -> dict:
    s = Score("Vijay Kedia", "SMILE: Small size, Medium experience, Large aspiration, Extra-large market", max_points=12.5)
    mc = m.get("mcap_cr")
    if mc is not None and mc > 30000:
        s.na_reason = f"Market cap ₹{mc:,.0f} cr is no longer 'small in size'."
        return s.result()
    s.add(None if mc is None else mc < 10000, 2.5, "Small in size (< ₹10,000 cr)", "Not small enough for SMILE", "Market cap unavailable")
    s.add(None if m.get("years_available") is None else m["years_available"] >= 7 and m.get("loss_years", 0) <= 1, 2.5,
          "Medium experience: ≥7 years of mostly profitable history", "Track record short or loss-making", "")
    capint = None
    a = c.annual
    if a and a[-1].capex is not None and a[-1].sales:
        capint = a[-1].capex / a[-1].sales
    s.add(None if capint is None and m.get("rev_cagr_3") is None else ((capint or 0) > 0.08 or (m.get("rev_cagr_3") or 0) > 20), 2.5,
          "Large aspiration (proxy: heavy reinvestment or >20% growth)", "Little sign of expansion ambition", "")
    s.add(bool(c.tailwinds), 2.5, "Extra-large market (proxy: identified structural tailwind)", "No large addressable-market tailwind identified")
    s.add(_gt(m.get("profit_cagr_3"), 10), 2.5, "Aspiration is converting into profit growth (3y profit CAGR > 10%)",
          "Profits aren't growing. Aspiration isn't yet showing in results", "Profit history unavailable")
    s.caveat = "Aspiration and market size are qualitative. These are data proxies. Read management commentary."
    return s.result()


def kamath_lens(c, m, t, macro) -> dict:
    s = Score("Nikhil Kamath", "Independent and contrarian questioning")
    s.na_reason = ("No score. He hasn't published a scoring framework, and Arth won't invent one. "
                   "Below are Arth's questions, inspired by themes he has discussed publicly (independent thinking, "
                   "questioning consensus, market psychology, risk management).")
    qs = ["What does the consensus believe about this company, and what evidence would prove it wrong?"]
    if (m.get("fii_dii_change") or 0) > 5:
        qs.append("Institutional ownership has risen sharply. Is the idea already crowded?")
    if m.get("pe") and m.get("pe_hist_median") and m["pe"] > 1.3 * m["pe_hist_median"]:
        qs.append("The valuation is well above its own history. What has to go right, and is that already priced in?")
    if c.tailwinds:
        qs.append(f"Is the '{c.tailwinds[0]}' story already a popular narrative? Who loses if it plays out?")
    qs.append("How much of your portfolio would you risk if this thesis is wrong?")
    s.reasons = qs
    return s.result()


FRAMEWORKS: list[Callable] = [buffett, simons, lynch, graham, soros, bogle, damani, jhunjhunwala, agrawal_qglp,
                              kacholia, kedia_smile, kamath_lens]


def score_all(c: CompanyData, m: dict, technicals: dict | None, macro: MacroSnapshot | None) -> list[dict]:
    return [f(c, m, technicals or {}, macro) for f in FRAMEWORKS]


def conflicts(scores: list[dict]) -> list[str]:
    """Explain where frameworks disagree by ≥4 points."""
    out = []
    sc = {s["investor"]: s["score"] for s in scores if s["score"] is not None}
    pairs = [("Warren Buffett", "Benjamin Graham", "Quality looks strong but the price doesn't meet Graham's value test. "
              "Classic 'great company vs. great investment' tension."),
             ("Peter Lynch", "Benjamin Graham", "Growth-adjusted valuation looks fine, but static value metrics don't."),
             ("Jim Simons", "Warren Buffett", "Price momentum and business quality point in different directions.")]
    for a, b, msg in pairs:
        if a in sc and b in sc and abs(sc[a] - sc[b]) >= 4:
            hi, lo = (a, b) if sc[a] > sc[b] else (b, a)
            out.append(f"{hi} ({sc[hi]}) vs {lo} ({sc[lo]}): {msg}")
    return out
