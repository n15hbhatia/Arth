"""Financial calculation tests with hand-verified expected values."""
import math
from datetime import date, timedelta

import numpy as np
import pytest

from app.analytics import mutual_funds as mf
from app.analytics import technicals as ta
from app.analytics import valuation as val
from app.analytics.ratios import cagr, coeff_variation, compute_metrics, safe_div, series_cagr, slope
from app.models import AnnualRow, CompanyData, DataPoint, Freshness, Fund, QuarterRow


def test_cagr_basic():
    assert cagr(100, 200, 5) == pytest.approx(14.8698, rel=1e-4)       # 2^(1/5)-1
    assert cagr(100, 100, 3) == pytest.approx(0.0)


@pytest.mark.parametrize("s,e,y", [(0, 100, 5), (-10, 100, 5), (100, -5, 5), (100, 200, 0), (None, 1, 1)])
def test_cagr_undefined(s, e, y):
    assert cagr(s, e, y) is None


def test_series_cagr_needs_enough_points():
    assert series_cagr([1, 2, 3], 5) is None
    assert series_cagr([100, 110, 121], 2) == pytest.approx(10.0)


def test_safe_div_and_stats():
    assert safe_div(1, 0) is None and safe_div(None, 2) is None
    assert coeff_variation([10, 10, 10]) == 0
    assert slope([1, 2, 3, 4]) == pytest.approx(1.0)
    assert slope([None, 1]) is None


def _company(**kw):
    rows = []
    for i, y in enumerate(range(2017, 2027)):
        s = 1000 * 1.1 ** i
        rows.append(AnnualRow(year=f"FY{y}", sales=s, operating_profit=0.2 * s, other_income=10, depreciation=30,
                              interest=20, pbt=0.2 * s - 40, tax=0.25 * (0.2 * s - 40), net_profit=0.75 * (0.2 * s - 40),
                              cfo=0.15 * s, capex=0.05 * s, total_debt=200, equity=800 + 50 * i, cash=100,
                              current_assets=500, current_liabilities=250, receivables=0.1 * s, inventory=0.1 * s, shares_cr=10))
    return CompanyData(symbol="TEST", name="Test Co", sector="Consumer", industry="Test", annual=rows,
                       price=DataPoint(value=500, freshness=Freshness.eod), **kw)


def test_metrics_hand_checked():
    c = _company()
    m = compute_metrics(c)
    assert m["rev_cagr_5"] == pytest.approx(10.0, abs=1e-6)
    last = c.annual[-1]
    assert m["de"] == pytest.approx(200 / last.equity)
    assert m["interest_coverage"] == pytest.approx((last.pbt + 20) / 20)
    assert m["opm_latest"] == pytest.approx(20.0)
    # ROCE = EBIT / avg(equity+debt)
    ebit = last.pbt + last.interest
    ce = (last.equity + 200 + c.annual[-2].equity + 200) / 2
    assert m["roce_latest"] == pytest.approx(ebit / ce * 100)
    # Valuation basis falls back to the latest FY when < 4 quarters exist
    assert m["earnings_basis"] == "FY2026"
    assert m["pe"] == pytest.approx(500 * 10 / last.net_profit)
    assert m["ev_cr"] == pytest.approx(5000 + 200 - 100)
    assert m["current_ratio"] == pytest.approx(2.0)


def test_ttm_basis_used_with_four_quarters():
    c = _company(quarterly=[QuarterRow(period=p, sales=500, operating_profit=100, net_profit=50) for p in "ABCD"])
    m = compute_metrics(c)
    assert m["earnings_basis"] == "TTM to D"
    assert m["pe"] == pytest.approx(5000 / 200)


def test_missing_data_does_not_crash():
    c = CompanyData(symbol="X", name="X", sector="S", industry="I")
    assert compute_metrics(c) == {"years_available": 0, "is_financial": False}
    v = val.value_company(c, {})
    assert "Insufficient data" in v["warnings"][0]


def test_negative_earnings_gives_no_pe():
    c = _company()
    for r in c.annual:
        r.net_profit = -10
    m = compute_metrics(c)
    assert m["pe"] is None and m["peg"] is None


# ---------- valuation ----------
def test_dcf_matches_closed_form_for_zero_growth():
    # Zero stage-1 growth & terminal growth g=0: value = FCF / r (perpetuity)
    v = val.dcf_per_share(fcf0=100, growth=0, years=10, terminal_g=0, discount=10, net_debt=0, shares=1)
    assert v == pytest.approx(1000, rel=1e-9)


def test_dcf_rejects_invalid_inputs():
    assert val.dcf_per_share(-5, 10, 10, 4, 12, 0, 1) is None
    assert val.dcf_per_share(100, 10, 10, 12, 12, 0, 1) is None   # r must exceed g


def test_reverse_dcf_round_trip():
    price = val.dcf_per_share(100, 12, 10, 5, 12, 50, 2)
    g = val.reverse_dcf_growth(price, 100, 10, 5, 12, 50, 2)
    assert g == pytest.approx(12, abs=0.01)


def test_graham():
    assert val.graham_number(10, 100) == pytest.approx(math.sqrt(22500))
    assert val.graham_number(-1, 100) is None
    # g capped at 15
    assert val.graham_formula(10, 40, 7.5) == val.graham_formula(10, 15, 7.5)
    assert val.graham_formula(10, 0, 4.4) == pytest.approx(85.0)


def test_epv():
    assert val.epv_per_share(100, 25, 10, 50, 150, 1) == pytest.approx(650)


# ---------- technicals ----------
def test_sma_ema_rsi():
    x = np.arange(1, 31, dtype=float)
    assert ta.sma(x, 5)[-1] == pytest.approx(28.0)
    assert ta.rsi(x)[-1] == pytest.approx(100.0)            # only gains
    y = np.array([44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.10, 45.42, 45.84, 46.08, 45.89, 46.03, 45.61, 46.28, 46.28])
    # Wilder's classic example: first RSI ≈ 70.53
    assert ta.rsi(y)[14] == pytest.approx(70.53, abs=0.1)
    e = ta.ema(np.full(40, 7.0), 10)
    assert e[-1] == pytest.approx(7.0)


def _bars(n=300, end=None, start_price=100.0):
    from app.models import PriceBar
    end = end or date.today()
    out, d, p = [], end, start_price
    dates = []
    while len(dates) < n:
        if d.weekday() < 5:
            dates.append(d)
        d -= timedelta(days=1)
    rng = np.random.default_rng(1)
    for dt in reversed(dates):
        p *= 1 + rng.normal(0.001, 0.01)
        out.append(PriceBar(d=dt, o=p, h=p * 1.01, l=p * 0.99, c=p, v=1000))
    return out


def test_setup_blocked_for_synthetic_and_stale():
    bars = _bars()
    t = ta.analyze(bars, Freshness.synthetic)
    assert t["setup_allowed"] is False and "synthetic" in t["setup_block_reason"]
    old = _bars(end=date.today() - timedelta(days=30))
    t2 = ta.analyze(old, Freshness.eod)
    assert t2["setup_allowed"] is False and "trading days old" in t2["setup_block_reason"]


def test_setup_generated_for_fresh_real_data():
    t = ta.analyze(_bars(), Freshness.eod)
    assert t["setup_allowed"] is True
    s = t["setup"]
    assert s["stop_loss"] < s["entry_zone"][0] <= s["entry_zone"][1]
    assert s["targets"][0] > s["entry_zone"][1]


def test_technicals_need_history():
    assert ta.analyze(_bars(30), Freshness.eod)["available"] is False


# ---------- mutual funds ----------
def test_max_drawdown_and_cagr():
    nav = np.array([100, 120, 90, 130.0])
    assert mf.max_drawdown(nav) == pytest.approx(-25.0)
    navs = 100 * 1.1 ** (np.arange(253) / 252)
    assert mf.cagr_from(navs, 252) == pytest.approx(10.0, rel=1e-6)


def test_fund_flags_regular_idcw():
    f = Fund(scheme_code="1", name="X", amc="A", category="Large Cap", plan="regular", option="idcw", benchmark="B",
             expense_ratio=2.0, nav_history=[(date(2020, 1, 1) + timedelta(days=i), 10 + i * 0.01) for i in range(400)],
             holdings=[{"symbol": "A", "weight": .3}, {"symbol": "B", "weight": .2}])
    r = mf.analyze_fund(f)
    joined = " ".join(r["flags"])
    assert "Regular plan" in joined and "IDCW" in joined and "High expense" in joined and "Concentrated" in joined


def test_overlap():
    a = Fund(scheme_code="a", name="A", amc="", category="", benchmark="", holdings=[{"symbol": "X", "weight": .1}, {"symbol": "Y", "weight": .2}])
    b = Fund(scheme_code="b", name="B", amc="", category="", benchmark="", holdings=[{"symbol": "X", "weight": .3}, {"symbol": "Z", "weight": .2}])
    assert mf.overlap(a, b)["overlap_pct"] == pytest.approx(10.0)
