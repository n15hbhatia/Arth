"""Integration tests: adapters, parsing, API, framework honesty, AI guards."""
import io
from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook

from app.ai.agent import ResearchAgent, grounding_check
from app.analytics.frameworks import kamath_lens, score_all
from app.analytics.ratios import compute_metrics
from app.data.amfi import AmfiAdapter, parse_navall
from app.data.base import AdapterUnavailable
from app.data.registry import get_registry
from app.data.screener_export import ScreenerParseError, parse_data_sheet, parse_screen_csv
from app.main import app

client = TestClient(app)


# ---------- Screener export parser ----------
def make_data_sheet() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Data Sheet"
    years = [datetime(y, 3, 31) for y in range(2017, 2027)]
    ws.append(["META"]); ws.append(["Company Name", "Sample Industries Ltd"]); ws.append(["Current Price", 950])
    ws.append([]); ws.append(["PROFIT & LOSS"]); ws.append(["Report Date", *years])
    sales = [1000 * 1.12 ** i for i in range(10)]
    ws.append(["Sales", *sales])
    ws.append(["Other Income", *[10] * 10]); ws.append(["Depreciation", *[40] * 10]); ws.append(["Interest", *[15] * 10])
    pbt = [s * 0.18 - 45 for s in sales]
    ws.append(["Profit before tax", *pbt]); ws.append(["Tax", *[p * .25 for p in pbt]]); ws.append(["Net profit", *[p * .75 for p in pbt]])
    ws.append(["Dividend Amount", *[20] * 10])
    ws.append(["Quarters"]); ws.append(["Report Date", datetime(2026, 6, 30), datetime(2026, 9, 30)])
    ws.append(["Sales", 800, 820]); ws.append(["Net profit", 80, 85]); ws.append(["Operating Profit", 150, 155])
    ws.append(["BALANCE SHEET"]); ws.append(["Report Date", *years])
    ws.append(["Equity Share Capital", *[10] * 10]); ws.append(["Reserves", *[500 + 60 * i for i in range(10)]])
    ws.append(["Borrowings", *[150] * 10]); ws.append(["Net Block", *[400 + 30 * i for i in range(10)]])
    ws.append(["Capital Work in Progress", *[20] * 10]); ws.append(["Receivables", *[s * .1 for s in sales]])
    ws.append(["Inventory", *[s * .12 for s in sales]]); ws.append(["Cash & Bank", *[50] * 10])
    ws.append(["No. of Equity Shares", *[100000000] * 10])
    ws.append(["CASH FLOW:"]); ws.append(["Report Date", *years]); ws.append(["Cash from Operating Activity", *[s * .14 for s in sales]])
    buf = io.BytesIO(); wb.save(buf)
    return buf.getvalue()


def test_parse_data_sheet():
    c = parse_data_sheet(make_data_sheet(), "sample.xlsx")
    assert c.name == "Sample Industries Ltd" and len(c.annual) == 10
    a = c.annual[-1]
    assert a.year == "FY2026" and a.shares_cr == pytest.approx(10.0)
    assert a.operating_profit == pytest.approx(a.pbt + 15 + 40 - 10)
    assert a.capex == pytest.approx(30 + 40)               # Δ fixed assets + depreciation
    assert c.annual[0].capex is None                        # can't estimate the first year
    assert c.price.value == 950 and c.price.freshness.value == "stale"
    assert len(c.quarterly) == 2
    m = compute_metrics(c)
    assert m["rev_cagr_5"] == pytest.approx(12.0, abs=1e-6)


def test_parse_rejects_wrong_file():
    wb = Workbook(); buf = io.BytesIO(); wb.save(buf)
    with pytest.raises(ScreenerParseError):
        parse_data_sheet(buf.getvalue())


def test_parse_screen_csv():
    csv = b"S.No.,Name,NSE Code,Current Price Rs.,Market Capitalization Rs.Cr.,Price to Earning,Return on capital employed %\n1,Foo Ltd,FOO,100,5000,20.5,25\n"
    rows, src = parse_screen_csv(csv)
    assert rows[0]["symbol"] == "FOO" and rows[0]["pe"] == 20.5 and rows[0]["roce"] == 25
    assert src.freshness.value == "eod"


# ---------- AMFI ----------
NAV_TXT = """Scheme Code;ISIN Div Payout/ ISIN Growth;ISIN Div Reinvestment;Scheme Name;Net Asset Value;Date

Open Ended Schemes(Equity Scheme - Flexi Cap Fund)

Sample Mutual Fund

100001;INF000A01AA1;-;Sample Flexi Cap Fund - Direct Plan - Growth;85.1234;04-Dec-2026
100002;INF000A01AB9;INF000A01AC7;Sample Flexi Cap Fund - Regular Plan - IDCW;40.5;04-Dec-2026
100003;INF000A01AD5;-;Sample Broken Fund;N.A.;04-Dec-2026
"""


def test_parse_navall():
    rows = parse_navall(NAV_TXT)
    assert len(rows) == 2
    assert rows[0]["plan"] == "direct" and rows[0]["option"] == "growth" and rows[0]["nav"] == 85.1234
    assert rows[1]["plan"] == "regular" and rows[1]["option"] == "idcw"
    assert rows[0]["amc"] == "Sample Mutual Fund" and "Flexi Cap" in rows[0]["category"]


def test_amfi_network_failure_is_reported():
    a = AmfiAdapter("https://invalid.invalid/NAVAll.txt")
    with pytest.raises(AdapterUnavailable):
        a.refresh(timeout=2)
    assert "failed" in a.notes().lower()


# ---------- Frameworks honesty ----------
def test_frameworks_na_where_unsuitable():
    reg = get_registry()
    bank = reg.get_company("DEMOBANK")
    scores = {s["investor"]: s for s in score_all(bank, compute_metrics(bank), {}, None)}
    assert scores["Benjamin Graham"]["score"] is None and "banks" in scores["Benjamin Graham"]["na_reason"]
    assert scores["George Soros"]["score"] is None          # no macro snapshot passed
    assert scores["Jim Simons"]["score"] is None            # no technicals passed
    k = scores["Nikhil Kamath"]
    assert k["score"] is None and "won't invent" in k["na_reason"]


def test_every_score_has_reasons():
    reg = get_registry()
    r = client.get("/api/companies/DEMOSMALL/report").json()
    for f in r["frameworks"]:
        assert f["reasons"], f["investor"]
        assert f["score"] is None or 0 <= f["score"] <= 10
        if f["score"] is None:
            assert f["na_reason"]


# ---------- API ----------
def test_report_endpoint_labels_synthetic():
    r = client.get("/api/companies/DEMOCONS/report")
    assert r.status_code == 200
    d = r.json()
    assert d["synthetic"] is True
    assert d["confidence"]["level"] == "Demo"
    assert all(s["freshness"] == "synthetic" for s in d["sources"])
    assert d["technicals"]["setup_allowed"] is False      # never trade levels from synthetic prices
    assert d["category"] in [
        "High-quality business at an attractive valuation", "High-quality business but expensive", "Emerging growth opportunity",
        "Undervalued but financially risky", "Speculative opportunity", "Avoid or insufficient evidence"]


def test_unknown_symbol_404():
    assert client.get("/api/companies/NOPE/report").status_code == 404


def test_screen_and_radar():
    r = client.post("/api/screen", json={"filters": [{"field": "de", "op": "<", "value": 0.3}]}).json()
    assert all(x["de"] < 0.3 for x in r["results"])
    rad = client.get("/api/radar").json()
    assert "compounders" in rad["presets"]


def test_portfolio_flow_detects_duplicates():
    h1 = client.post("/api/portfolio/holdings", json={"kind": "stock", "identifier": "DEMOCONS", "qty": 100, "avg_cost": 300}).json()
    client.post("/api/portfolio/holdings", json={"kind": "fund", "identifier": "DEMO-MF-002", "qty": 1000, "avg_cost": 40})
    a = client.get("/api/portfolio/analysis").json()
    assert a["total_value"] > 0
    assert any(d["symbol"] == "DEMOCONS" for d in a["duplicated_exposure"])
    assert client.post("/api/portfolio/holdings", json={"kind": "stock", "identifier": "X", "qty": -1, "avg_cost": 1}).status_code == 400


def test_watchlist_and_library():
    assert client.post("/api/watchlist/DEMOIT").status_code == 200
    w = client.get("/api/watchlist").json()
    assert any(x["symbol"] == "DEMOIT" for x in w)
    nid = client.post("/api/library/report/DEMOIT").json()["id"]
    assert any(n["id"] == nid for n in client.get("/api/library").json())


def test_upload_screener_company_roundtrip():
    r = client.post("/api/upload/screener-company", files={"file": ("sample.xlsx", make_data_sheet())},
                    data={"symbol": "SAMPLE", "sector": "Capital Goods"})
    assert r.status_code == 200 and r.json()["years"] == 10
    rep = client.get("/api/companies/SAMPLE/report").json()
    assert rep["synthetic"] is False
    assert rep["sources"][0]["adapter"] == "screener_export"
    assert rep["technicals"].get("available") is False      # no price history → no technicals, no setup


def test_upload_bad_file_422():
    r = client.post("/api/upload/screener-company", files={"file": ("x.xlsx", make_empty_xlsx())})
    assert r.status_code == 422


def make_empty_xlsx():
    wb = Workbook(); buf = io.BytesIO(); wb.save(buf); return buf.getvalue()


# ---------- AI guards ----------
def test_grounding_check_flags_invented_numbers():
    tool = ['{"pe": 56.03, "roce_avg_5": 21.84, "price": 1234.5}']
    ok = "P/E is 56.0 and 5y ROCE is 21.8%, price ₹1,234.5."
    assert grounding_check(ok, tool) == []
    bad = "P/E is 56.0 but analysts expect EPS of 87.3 and ROCE of 34.2%."
    flagged = grounding_check(bad, tool)
    assert any("87.3" in f for f in flagged) and any("34.2" in f for f in flagged)


def test_offline_chat_routes_and_labels():
    r = client.post("/api/chat", json={"messages": [{"role": "user", "content": "Analyse DEMODEF"}]}).json()
    assert r["mode"] == "offline"
    assert "Fictitious demo company" in r["answer"]
    assert any(c["tool"] == "get_company_report" for c in r["tool_calls"])


class FakeBlock:
    def __init__(self, **kw):
        self.__dict__.update(kw)

    def model_dump(self):
        return {k: v for k, v in self.__dict__.items()}


class FakeClient:
    """Simulates Claude: first calls a tool, then answers with one grounded and one invented figure."""
    def __init__(self):
        self.calls = 0
        self.messages = self

    def create(self, **kw):
        self.calls += 1
        if self.calls == 1:
            return FakeBlock(content=[FakeBlock(type="tool_use", id="t1", name="get_company_report",
                                                input={"symbol": "DEMOIT", "sections": ["metrics"]})])
        if self.calls == 2:
            return FakeBlock(content=[FakeBlock(type="text", text="Demo IT has a target price of ₹9,999 per share. " * 12)])
        return FakeBlock(content=[FakeBlock(type="text", text="### Counterpoints & checks\n- Target price not in data.")])


def test_agent_loop_with_fake_claude_flags_hallucination():
    from app.db.store import get_store
    agent = ResearchAgent(get_registry(), get_store(), client=FakeClient())
    res = agent.chat([{"role": "user", "content": "What's DEMOIT's target?"}])
    assert res["mode"] == "claude"
    assert res["tool_calls"][0]["tool"] == "get_company_report"
    assert any("9,999" in u for u in res["ungrounded_numbers"])
    assert "Counterpoints" in res["counterpoints"]
    assert any(s["freshness"] == "synthetic" for s in res["sources"])
