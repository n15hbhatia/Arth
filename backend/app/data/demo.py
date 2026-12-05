"""Synthetic demo dataset.

Every company, fund and index here is FICTITIOUS. Names are prefixed "Demo" and symbols
with "DEMO" so they can never be mistaken for real securities. All Sources are tagged
Freshness.synthetic, which the UI and the AI surface prominently.

The data is generated deterministically from seeds so tests are reproducible.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from functools import lru_cache

import numpy as np

from app.data.base import SourceAdapter
from app.models import (AnnualRow, CompanyData, DataPoint, Freshness, Fund, MacroSnapshot,
                        PriceBar, QuarterRow, ShareholdingRow, Source)

AS_OF = date(2026, 12, 4)
GEN_AT = datetime(2026, 12, 4, 18, 0, tzinfo=timezone.utc)
SRC_FUND = Source(id="demo-fund", adapter="demo", label="Arth demo dataset — synthetic fundamentals",
                  retrieved_at=GEN_AT, reporting_period="FY2016–FY2026 (synthetic)",
                  freshness=Freshness.synthetic, note="Fictitious company. Not real data.")
SRC_PX = Source(id="demo-px", adapter="demo", label="Arth demo dataset — synthetic prices",
                retrieved_at=GEN_AT, reporting_period=f"to {AS_OF.isoformat()} (synthetic)",
                freshness=Freshness.synthetic, note="Simulated price path. Not real data.")
SRC_MF = Source(id="demo-mf", adapter="demo", label="Arth demo dataset — synthetic fund NAVs",
                retrieved_at=GEN_AT, freshness=Freshness.synthetic, note="Fictitious funds.")
SRC_MACRO = Source(id="demo-macro", adapter="demo", label="Arth demo macro snapshot (illustrative)",
                   retrieved_at=GEN_AT, freshness=Freshness.synthetic,
                   note="Illustrative values only — connect RBI/MOSPI sources for real data.")

# (symbol, name, sector, industry, rev0, rev_growth, growth_noise, opm, opm_drift, debt_ratio,
#  capex_int, cash_conv, shares, price_mult(PE), vol, promoter, pledge, fin, tailwinds, description)
SPECS = [
    ("DEMOCONS", "Demo Consumer Brands Ltd", "Consumer", "FMCG — packaged foods", 4200, .11, .03, .21, .002, .05, .04, .95, 48, 55, .20, 62, 0, False,
     ["Rural consumption recovery", "Premiumisation"],
     "Makes and sells packaged snacks, beverages and staples under its own brands through ~2 million retail outlets."),
    ("DEMORETAIL", "Demo Value Retail Ltd", "Consumer", "Retail — value fashion & grocery", 3100, .24, .04, .09, .003, .15, .10, .85, 65, 85, .27, 71, 0, False,
     ["Formalisation of retail", "Tier-2/3 city expansion"],
     "Operates a chain of value-priced fashion and grocery stores, mostly in tier-2 and tier-3 cities, owning most of its store sites."),
    ("DEMODEF", "Demo Defence Electronics Ltd", "Capital Goods", "Defence electronics", 900, .26, .06, .19, .006, .10, .09, .70, 22, 60, .38, 58, 0, False,
     ["Defence indigenisation", "Export orders", "Import substitution"],
     "Designs and manufactures radar sub-systems, avionics and electronic warfare modules for defence forces and global OEMs."),
    ("DEMOEMS", "Demo Electronics Manufacturing Ltd", "Capital Goods", "Electronics manufacturing services", 2400, .32, .08, .07, .002, .45, .12, .55, 30, 70, .45, 55, 4, False,
     ["PLI scheme", "China+1 supply chains"],
     "Contract manufacturer assembling consumer electronics, telecom equipment and EV components for global and Indian brands."),
    ("DEMOPOWER", "Demo Power Transmission Ltd", "Utilities & Power", "Power infrastructure — T&D EPC", 5200, .14, .07, .11, .004, .70, .06, .60, 120, 28, .32, 49, 12, False,
     ["Renewable grid integration", "Government capex"],
     "Builds high-voltage transmission lines and substations under EPC contracts, with a growing order book from renewable-energy evacuation."),
    ("DEMOCHEM", "Demo Specialty Chemicals Ltd", "Chemicals", "Specialty chemicals", 1800, .09, .12, .18, -.008, .35, .11, .75, 40, 32, .34, 66, 0, False,
     ["China+1 sourcing"],
     "Produces fluorine-based intermediates used in agrochemicals and pharmaceuticals; about 55% of revenue is exported."),
    ("DEMOPHARMA", "Demo Generic Pharma Ltd", "Healthcare", "Pharmaceuticals — generics", 6100, .08, .04, .22, .000, .12, .06, .90, 80, 26, .22, 52, 0, False,
     ["US generic approvals"],
     "Develops and sells generic formulations in India and the US, plus a small active-ingredient (API) business."),
    ("DEMODIAG", "Demo Diagnostics Ltd", "Healthcare", "Diagnostics labs", 650, .17, .05, .27, .001, .00, .07, 1.05, 15, 62, .26, 44, 0, False,
     ["Healthcare formalisation"],
     "Runs a network of pathology labs and collection centres in western and southern India."),
    ("DEMOAUTO", "Demo Auto Components Ltd", "Auto", "Auto components", 7800, .06, .10, .10, -.004, .80, .07, .50, 16, 14, .30, 38, 22, False,
     [],
     "Supplies castings and forgings to passenger-vehicle and commercial-vehicle makers; highly cyclical and dependent on a few customers."),
    ("DEMOSMALL", "Demo Precision Engineering Ltd", "Capital Goods", "Industrial automation components", 240, .29, .07, .16, .006, .20, .14, .70, 8, 45, .48, 68, 0, False,
     ["Industrial automation", "Manufacturing capex"],
     "Small maker of precision motion-control components (linear guides, actuators) for factory automation, with expanding capacity."),
    ("DEMOIT", "Demo IT Services Ltd", "Technology", "IT services", 12000, .10, .03, .24, -.002, .00, .02, 1.00, 210, 24, .23, 72, 0, False,
     ["AI services demand"],
     "Provides software development and IT outsourcing to US and European enterprises."),
    ("DEMOBANK", "Demo Small Finance Bank Ltd", "Financials", "Bank — small finance", 3600, .22, .03, .30, .000, 7.0, .01, 1.0, 110, 16, .30, 25, 0, True,
     ["Financial inclusion"],
     "Lends to micro-enterprises and affordable-housing borrowers and takes retail deposits. Bank metrics (NIM, GNPA, CASA) are not in the demo dataset."),
]

SECTOR_PERF_SEED = 7


def _fy(i: int, n: int) -> str:
    return f"FY{2026 - (n - 1 - i)}"


@lru_cache(maxsize=None)
def _company(symbol: str) -> CompanyData:
    spec = next(s for s in SPECS if s[0] == symbol)
    (sym, name, sector, industry, rev0, g, gn, opm, drift, debt_ratio, capex_int, cash_conv,
     shares, pe_mult, vol, promoter, pledge, fin, tailwinds, desc) = spec
    rng = np.random.default_rng(sum(map(ord, sym)))
    n = 11
    annual: list[AnnualRow] = []
    rev = rev0
    eq = rev0 * 0.6 if not fin else rev0 * 1.4
    for i in range(n):
        if i:
            growth = g + rng.normal(0, gn)
            if sym == "DEMOAUTO" and i in (4, 5):
                growth = -0.12
            if sym == "DEMOCHEM" and i >= 8:
                growth = -0.04 + rng.normal(0, .02)
            rev = rev * (1 + growth)
        m = max(0.02, opm + drift * i + rng.normal(0, 0.012))
        op = rev * m
        dep = rev * (0.035 if not fin else 0.01)
        debt = (eq * debt_ratio) * (1 + rng.normal(0, .05))
        interest = debt * (0.085 if not fin else 0.065) if not fin else rev * 0.45
        oi = rev * 0.012
        pbt = op - dep - (interest if not fin else 0) + oi
        tax = max(0.0, pbt * 0.25)
        np_ = pbt - tax
        cfo = np_ * cash_conv + dep * 0.8 + rng.normal(0, abs(np_) * .08)
        capex = rev * capex_int * (1 + rng.normal(0, .15))
        div = max(0.0, np_ * 0.3)
        eq = eq + np_ - div
        cash = rev * (0.08 if debt_ratio < .3 else 0.03)
        ca = rev * 0.45
        cl = rev * (0.22 if debt_ratio < .5 else 0.33)
        sh = shares * (1 + (0.04 if sym == "DEMOEMS" and i >= 6 else 0) * (i - 5 if i >= 6 else 0))
        annual.append(AnnualRow(
            year=_fy(i, n), sales=round(rev, 1), operating_profit=round(op, 1), other_income=round(oi, 1),
            depreciation=round(dep, 1), interest=round(interest, 1), pbt=round(pbt, 1), tax=round(tax, 1),
            net_profit=round(np_, 1), dividend=round(div, 1), cfo=round(cfo, 1), capex=round(capex, 1),
            total_debt=round(max(debt, 0), 1), equity=round(eq, 1), cash=round(cash, 1),
            total_assets=round(eq + debt + cl, 1), current_assets=round(ca, 1), current_liabilities=round(cl, 1),
            receivables=round(rev * (0.12 + (0.01 * i if sym == "DEMOEMS" else 0)), 1),
            inventory=round(rev * 0.1, 1), shares_cr=round(sh, 2)))

    last = annual[-1]
    q = []
    base_q = last.sales / 4
    for k, p in enumerate(["Dec 2024", "Mar 2025", "Jun 2025", "Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]):
        s = base_q * (1 + g) ** ((k - 4) / 4) * (1 + rng.normal(0, .03))
        mm = max(0.02, opm + drift * 10 + rng.normal(0, .01))
        npm = last.net_profit / last.sales
        q.append(QuarterRow(period=p, sales=round(s, 1), operating_profit=round(s * mm, 1),
                            net_profit=round(s * npm * (1 + rng.normal(0, .05)), 1)))

    shp = []
    for k, p in enumerate(["Dec 2023", "Jun 2024", "Dec 2024", "Jun 2025", "Dec 2025", "Sep 2026"]):
        pr = promoter - (0.8 * k if sym in ("DEMOAUTO", "DEMOPOWER") else 0)
        fii = 8 + k * (1.2 if sym in ("DEMODEF", "DEMOSMALL", "DEMORETAIL") else 0.2)
        dii = 10 + k * 0.6
        shp.append(ShareholdingRow(period=p, promoter=round(pr, 2), fii=round(fii, 2), dii=round(dii, 2),
                                   public=round(100 - pr - fii - dii, 2), pledged=float(pledge)))

    # Price path = EPS (interpolated across fiscal years) × a mean-reverting P/E multiple × daily noise.
    days = 2500
    dates: list[date] = []
    d = AS_OF
    while len(dates) < days:
        if d.weekday() < 5:
            dates.append(d)
        d -= timedelta(days=1)
    dates.reverse()
    fy_eps = {int(r.year[2:]): max(r.net_profit, 0.05 * r.sales * 0.02) / r.shares_cr for r in annual}
    def eps_at(dt: date) -> float:
        fy = dt.year + (1 if dt.month > 3 else 0)       # FY ends in March
        e0 = fy_eps.get(fy - 1, fy_eps[min(fy_eps)])
        e1 = fy_eps.get(fy, fy_eps[max(fy_eps)])
        frac = ((dt.month - 4) % 12) / 12
        return e0 + (e1 - e0) * frac
    log_pe = np.zeros(days)
    for i in range(1, days):
        log_pe[i] = log_pe[i - 1] * 0.996 + rng.normal(0, vol / np.sqrt(252) * 0.8)
    noise = rng.normal(0, vol / np.sqrt(252) * 0.35, days)
    path = np.array([eps_at(dt) for dt in dates]) * pe_mult * np.exp(log_pe + noise)
    bars: list[PriceBar] = []
    for dt, c in zip(dates, path):
        spread = c * vol / np.sqrt(252)
        o = c * (1 + rng.normal(0, .004))
        bars.append(PriceBar(d=dt, o=round(o, 2), h=round(max(o, c) + abs(rng.normal(0, spread * .5)), 2),
                             l=round(min(o, c) - abs(rng.normal(0, spread * .5)), 2), c=round(float(c), 2),
                             v=float(int(abs(rng.normal(1, .3)) * 2e5 * (1 + 0.5 * np.sin(len(bars) / 40))))))

    return CompanyData(
        symbol=sym, name=name, sector=sector, industry=industry, is_financial=fin, description=desc,
        revenue_streams=[], tailwinds=tailwinds,
        customers=None, annual=annual, quarterly=q, shareholding=shp,
        price=DataPoint(value=bars[-1].c, source_id=SRC_PX.id, as_of=GEN_AT, period=AS_OF.isoformat(),
                        freshness=Freshness.synthetic),
        price_history=bars,
        peers=[s[0] for s in SPECS if s[2] == sector and s[0] != sym][:4],
        sources=[SRC_FUND, SRC_PX], fundamentals_source_id=SRC_FUND.id, price_source_id=SRC_PX.id)


@lru_cache(maxsize=None)
def _index() -> list[PriceBar]:
    rng = np.random.default_rng(42)
    days = 2500
    rets = rng.normal(0.00045, 0.14 / np.sqrt(252), days)
    path = np.exp(np.cumsum(rets))
    path = path / path[-1] * 25800
    dates, d = [], AS_OF
    while len(dates) < days:
        if d.weekday() < 5:
            dates.append(d)
        d -= timedelta(days=1)
    dates.reverse()
    return [PriceBar(d=dt, o=float(c), h=float(c) * 1.004, l=float(c) * .996, c=round(float(c), 2), v=0) for dt, c in zip(dates, path)]


FUND_SPECS = [
    # code, name, category, benchmark, ER, AUM, manager, since, turnover, index?, alpha_daily, beta, idio_vol, holdings
    ("DEMO-MF-001", "Demo Nifty 50 Index Fund", "Index Fund", "DEMO NIFTY 50", 0.18, 12000, "Passive desk", 2018, 4, True, 0.0, 1.0, 0.002,
     [("DEMOIT", .14), ("DEMOCONS", .12), ("DEMOPHARMA", .10), ("DEMOPOWER", .08), ("DEMOAUTO", .06), ("DEMOBANK", .05)]),
    ("DEMO-MF-002", "Demo Flexi Cap Fund", "Flexi Cap", "DEMO NIFTY 500 TRI", 0.72, 48000, "A. Rao", 2014, 18, False, 0.00012, 0.88, 0.035,
     [("DEMOCONS", .09), ("DEMOIT", .08), ("DEMODIAG", .06), ("DEMORETAIL", .05), ("DEMOPHARMA", .05)]),
    ("DEMO-MF-003", "Demo Bluechip Fund", "Large Cap", "DEMO NIFTY 100 TRI", 1.05, 31000, "S. Iyer", 2021, 42, False, -0.00004, 0.97, 0.03,
     [("DEMOIT", .11), ("DEMOCONS", .10), ("DEMOPHARMA", .08), ("DEMOAUTO", .07), ("DEMOPOWER", .06)]),
    ("DEMO-MF-004", "Demo Emerging Small Cap Fund", "Small Cap", "DEMO NIFTY SMALLCAP 250 TRI", 0.68, 22000, "R. Mehta", 2016, 25, False, 0.00015, 1.15, 0.07,
     [("DEMOSMALL", .06), ("DEMODEF", .05), ("DEMOEMS", .05), ("DEMODIAG", .04), ("DEMOCHEM", .04)]),
    ("DEMO-MF-005", "Demo Theme Defence & Manufacturing Fund", "Sectoral/Thematic", "DEMO NIFTY INDIA MANUFACTURING TRI", 0.95, 6000, "K. Shah", 2023, 60, False, -0.00002, 1.25, 0.09,
     [("DEMODEF", .14), ("DEMOEMS", .12), ("DEMOSMALL", .09), ("DEMOPOWER", .09), ("DEMOAUTO", .06)]),
    ("DEMO-MF-006", "Demo ELSS Tax Saver Fund", "ELSS", "DEMO NIFTY 500 TRI", 0.85, 9000, "P. Nair", 2019, 30, False, 0.00004, 0.95, 0.04,
     [("DEMOCONS", .08), ("DEMOPHARMA", .07), ("DEMOIT", .07), ("DEMOPOWER", .05), ("DEMORETAIL", .04)]),
]


@lru_cache(maxsize=None)
def _fund(code: str) -> Fund:
    sp = next(s for s in FUND_SPECS if s[0] == code)
    code, name, cat, bm, er, aum, mgr, since, turn, is_idx, alpha, beta, idio, hold = sp
    rng = np.random.default_rng(sum(map(ord, code)))
    idx = _index()
    closes = np.array([b.c for b in idx])
    mret = np.diff(closes) / closes[:-1]
    fret = alpha - er / 100 / 252 + beta * mret + rng.normal(0, idio / np.sqrt(252), len(mret))
    nav = 10 * np.cumprod(np.concatenate([[1.0], 1 + fret]))
    nav = nav / nav[0] * (30 + (sum(map(ord, code)) % 50))
    holdings = []
    for s, w in hold:
        c = _company(s)
        holdings.append({"symbol": s, "name": c.name, "weight": w, "sector": c.sector})
    rest = round(1 - sum(w for _, w in hold), 4)
    holdings.append({"symbol": "OTHERS", "name": "Other holdings (not itemised in demo)", "weight": rest, "sector": "Diversified"})
    return Fund(scheme_code=code, name=name, amc="Demo AMC", category=cat, benchmark=bm, expense_ratio=er, aum_cr=aum,
                manager=mgr, manager_since=since, turnover=turn, is_index=is_idx, holdings=holdings,
                nav_history=[(b.d, round(float(v), 4)) for b, v in zip(idx, nav)], source_id=SRC_MF.id)


class DemoAdapter(SourceAdapter):
    name = "demo"
    label = "Arth demo dataset (synthetic, fictitious companies)"
    priority = 900
    provides = {"fundamentals", "prices", "funds", "macro", "universe"}

    def notes(self) -> str:
        return "All entities are fictitious. Use for testing only."

    def list_symbols(self) -> list[str]:
        return [s[0] for s in SPECS]

    def get_company(self, symbol: str):
        return _company(symbol) if symbol in self.list_symbols() else None

    def get_prices(self, symbol, start, end):
        c = self.get_company(symbol)
        return [b for b in c.price_history if start <= b.d <= end] if c else []

    def list_funds(self):
        return [_fund(s[0]) for s in FUND_SPECS]

    def get_fund(self, code):
        return _fund(code) if any(s[0] == code for s in FUND_SPECS) else None

    def get_index(self, name: str):
        return _index()

    def get_macro(self):
        return MacroSnapshot(as_of="illustrative", repo_rate=5.5, repo_trend="easing", cpi=3.1, gdp_growth=7.0,
                             usd_inr=88.0, brent=68.0, fii_flow_month_cr=-9000, dii_flow_month_cr=21000,
                             source_id=SRC_MACRO.id)

    @staticmethod
    def sources() -> list[Source]:
        return [SRC_FUND, SRC_PX, SRC_MF, SRC_MACRO]
