from __future__ import annotations

import uuid
from datetime import date
from typing import Any, Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from app.ai.agent import ResearchAgent
from app.analytics import mutual_funds, screener, technicals
from app.analytics.portfolio import analyze_portfolio
from app.analytics.ratios import compute_metrics, round_metrics
from app.analytics.report import build_report, compare
from app.data.amfi import AmfiAdapter
from app.data.base import AdapterUnavailable
from app.data.registry import get_registry
from app.data.screener_export import ScreenerExportAdapter, ScreenerParseError
from app.db.store import get_store
from app.models import Holding

router = APIRouter(prefix="/api")


def _company_or_404(symbol: str):
    c = get_registry().get_company(symbol)
    if not c:
        raise HTTPException(404, f"No data for {symbol}. Upload a Screener.in export or check the symbol.")
    return c


@router.get("/health")
def health():
    from app.config import settings
    return {"ok": True, "demo_mode": settings.demo_mode, "ai": bool(settings.anthropic_api_key), "model": settings.claude_model}


@router.get("/sources")
def sources():
    return {"adapters": get_registry().status()}


@router.get("/market/overview")
def market_overview():
    reg = get_registry()
    idx, src = reg.get_index()
    movers, sectors = [], {}
    for s in reg.list_symbols():
        c = reg.get_company(s["symbol"])
        ph = c.price_history if c else []
        if len(ph) < 6:
            continue
        d1 = (ph[-1].c / ph[-2].c - 1) * 100
        w1 = (ph[-1].c / ph[-6].c - 1) * 100
        movers.append({"symbol": c.symbol, "name": c.name, "price": ph[-1].c, "change_1d": round(d1, 2), "change_1w": round(w1, 2),
                       "synthetic": s["synthetic"]})
        sectors.setdefault(c.sector, []).append(w1)
    macro = reg.get_macro()
    out = {
        "index": {"name": "DEMO NIFTY 50" if src and src.freshness.value == "synthetic" else "NIFTY 50",
                  "last": idx[-1].c if idx else None,
                  "change_1d": round((idx[-1].c / idx[-2].c - 1) * 100, 2) if len(idx) > 1 else None,
                  "series": [{"d": str(b.d), "c": b.c} for b in idx[-260:]],
                  "source": src.model_dump(mode="json") if src else None},
        "gainers": sorted(movers, key=lambda x: -x["change_1d"])[:5],
        "losers": sorted(movers, key=lambda x: x["change_1d"])[:5],
        "sectors": sorted([{"sector": k, "change_1w": round(sum(v) / len(v), 2)} for k, v in sectors.items()], key=lambda x: -x["change_1w"]),
        "macro": macro.model_dump() if macro else None,
        "macro_source": reg.source(macro.source_id).model_dump(mode="json") if macro and reg.source(macro.source_id) else None,
        "live": False,
        "note": "Live index levels need a licensed feed (e.g. Kite Connect). Values shown come from the sources listed.",
    }
    return out


@router.get("/companies")
def companies(q: str = ""):
    rows = get_registry().list_symbols()
    ql = q.lower()
    return [r for r in rows if not ql or ql in r["symbol"].lower() or ql in r["name"].lower() or ql in r["sector"].lower()]


@router.get("/companies/{symbol}/report")
def company_report(symbol: str):
    return build_report(_company_or_404(symbol), get_registry())


@router.get("/companies/{symbol}/technicals")
def company_technicals(symbol: str):
    c = _company_or_404(symbol)
    idx, _ = get_registry().get_index()
    return technicals.analyze(c.price_history, c.price.freshness if c.price else None, benchmark=idx)


class CompareReq(BaseModel):
    symbols: list[str]


@router.post("/compare")
def compare_companies(req: CompareReq):
    reg = get_registry()
    return compare([build_report(_company_or_404(s), reg) for s in req.symbols[:5]])


class ScreenReq(BaseModel):
    filters: list[dict] = []
    preset: Optional[str] = None
    sort: Optional[str] = "roce_avg_5"


@router.get("/screen/fields")
def screen_fields():
    return {"fields": screener.FIELDS, "presets": {k: v["label"] for k, v in screener.PRESETS.items()}}


@router.post("/screen")
def screen(req: ScreenReq):
    f: list[Any] = list(req.filters)
    if req.preset:
        f = list(screener.PRESETS[req.preset]["filters"]) + f
    return screener.run_screen(get_registry(), f, sort=req.sort)


@router.get("/radar")
def radar():
    return screener.radar(get_registry())


# ---------- Mutual funds ----------
@router.get("/funds")
def funds(category: str = "", q: str = ""):
    out = []
    for f in get_registry().list_funds():
        if category and category.lower() not in f.category.lower():
            continue
        if q and q.lower() not in f.name.lower():
            continue
        out.append({"scheme_code": f.scheme_code, "name": f.name, "amc": f.amc, "category": f.category, "plan": f.plan,
                    "option": f.option, "expense_ratio": f.expense_ratio, "aum_cr": f.aum_cr, "is_index": f.is_index,
                    "latest_nav": f.nav_history[-1] if f.nav_history else None, "source_id": f.source_id})
    return out[:500]


@router.get("/funds/{code}")
def fund_report(code: str):
    reg = get_registry()
    f = reg.get_fund(code)
    if not f:
        raise HTTPException(404, "Fund not found")
    idx, _ = reg.get_index()
    r = mutual_funds.analyze_fund(f, idx if (f.source_id or "").startswith("demo") else None)
    r["source"] = reg.source(f.source_id).model_dump(mode="json") if f.source_id and reg.source(f.source_id) else None
    return r


class FundCompareReq(BaseModel):
    codes: list[str]


@router.post("/funds/compare")
def funds_compare(req: FundCompareReq):
    return [fund_report(c) for c in req.codes[:4]]


@router.get("/funds/overlap/{a}/{b}")
def funds_overlap(a: str, b: str):
    reg = get_registry()
    fa, fb = reg.get_fund(a), reg.get_fund(b)
    if not fa or not fb:
        raise HTTPException(404, "Fund not found")
    return mutual_funds.overlap(fa, fb)


@router.post("/funds/refresh-amfi")
def refresh_amfi():
    a = get_registry().by_name("amfi")
    try:
        n = a.refresh()
        return {"ok": True, "schemes": n}
    except AdapterUnavailable as e:
        raise HTTPException(502, f"AMFI fetch failed: {e}")


# ---------- Portfolio ----------
class HoldingReq(BaseModel):
    kind: str
    identifier: str
    qty: float
    avg_cost: float


@router.get("/portfolio/holdings")
def list_holdings():
    return get_store().holdings()


@router.post("/portfolio/holdings")
def add_holding(h: HoldingReq):
    if h.kind not in ("stock", "fund") or h.qty <= 0 or h.avg_cost <= 0:
        raise HTTPException(400, "kind must be stock|fund; qty and avg_cost must be positive")
    return {"id": get_store().add_holding(h.kind, h.identifier.upper() if h.kind == "stock" else h.identifier, h.qty, h.avg_cost)}


@router.delete("/portfolio/holdings/{hid}")
def del_holding(hid: int):
    get_store().delete_holding(hid)
    return {"ok": True}


@router.get("/portfolio/analysis")
def portfolio_analysis():
    hs = [Holding(**h) for h in get_store().holdings()]
    if not hs:
        return {"empty": True}
    return analyze_portfolio(hs, get_registry())


# ---------- Watchlist ----------
WATCH_KEYS = ["price", "pe", "peg", "roce_latest", "opm_latest", "de", "promoter_latest", "pledged", "rev_cagr_3"]


@router.get("/watchlist")
def get_watchlist():
    reg, out = get_registry(), []
    for w in get_store().watchlist():
        c = reg.get_company(w["symbol"])
        if not c:
            out.append({"symbol": w["symbol"], "missing": True})
            continue
        m = round_metrics(compute_metrics(c))
        base = w["baseline"] or {}
        changes, alerts = {}, []
        for k in WATCH_KEYS:
            if m.get(k) is not None and base.get(k) not in (None, 0):
                changes[k] = {"then": base[k], "now": m[k], "pct": round((m[k] / base[k] - 1) * 100, 2)}
        if (m.get("pledged") or 0) > (base.get("pledged") or 0):
            alerts.append("Promoter pledge increased")
        if base.get("roce_latest") and m.get("roce_latest") and m["roce_latest"] < base["roce_latest"] - 3:
            alerts.append("ROCE down more than 3 pp since added")
        if base.get("pe") and m.get("pe") and m["pe"] < base["pe"] * 0.8:
            alerts.append("Valuation (P/E) has fallen 20%+ since added. Re-check the thesis and the entry")
        q = c.quarterly
        latest_q = q[-1].model_dump() if q else None
        out.append({"symbol": c.symbol, "name": c.name, "added_at": str(w["added_at"]), "metrics": {k: m.get(k) for k in WATCH_KEYS},
                    "changes": changes, "alerts": alerts, "latest_quarter": latest_q,
                    "synthetic": any(s.freshness.value == "synthetic" for s in c.sources)})
    return out


@router.post("/watchlist/{symbol}")
def add_watch(symbol: str):
    c = _company_or_404(symbol)
    m = round_metrics(compute_metrics(c))
    get_store().watch(c.symbol, {k: m.get(k) for k in WATCH_KEYS})
    return {"ok": True}


@router.delete("/watchlist/{symbol}")
def del_watch(symbol: str):
    get_store().unwatch(symbol.upper())
    return {"ok": True}


# ---------- Library ----------
class NoteReq(BaseModel):
    kind: str = "note"
    symbol: Optional[str] = None
    title: str
    body: str = ""
    payload: Optional[dict] = None


@router.get("/library")
def library(symbol: Optional[str] = None, kind: Optional[str] = None):
    return get_store().list_notes(symbol, kind)


@router.post("/library")
def add_note(n: NoteReq):
    return {"id": get_store().add_note(n.kind, n.symbol, n.title, n.body, n.payload)}


@router.post("/library/report/{symbol}")
def save_report(symbol: str):
    r = build_report(_company_or_404(symbol), get_registry())
    nid = get_store().add_note("report", r["symbol"], f"{r['name']}: research report",
                               f"{r['category']}. Overall {r['ratings']['overall']}/10. Confidence {r['confidence']['level']}.",
                               {"report": r})
    return {"id": nid}


@router.delete("/library/{nid}")
def del_note(nid: int):
    get_store().delete_note(nid)
    return {"ok": True}


# ---------- Uploads ----------
@router.post("/upload/screener-company")
async def upload_screener_company(file: UploadFile = File(...), symbol: str = Form(""), sector: str = Form(""),
                                  industry: str = Form("")):
    sx: ScreenerExportAdapter = get_registry().by_name("screener_export")
    content = await file.read()
    if len(content) > 10_000_000:
        raise HTTPException(413, "File too large")
    try:
        c = sx.ingest_company(content, file.filename or "upload.xlsx", symbol or None, sector or None, industry or None)
    except ScreenerParseError as e:
        raise HTTPException(422, str(e))
    get_store().audit("upload_screener_company", {"symbol": c.symbol, "file": file.filename, "years": len(c.annual)})
    return {"symbol": c.symbol, "name": c.name, "years": len(c.annual), "quarters": len(c.quarterly)}


@router.post("/upload/screener-screen")
async def upload_screener_screen(file: UploadFile = File(...)):
    sx: ScreenerExportAdapter = get_registry().by_name("screener_export")
    rows = sx.ingest_screen(await file.read(), file.filename or "screen.csv")
    get_store().audit("upload_screener_screen", {"rows": len(rows), "file": file.filename})
    return {"rows": len(rows)}


# ---------- AI chat ----------
class ChatReq(BaseModel):
    messages: list[dict]
    thread_id: Optional[str] = None


_agent: Optional[ResearchAgent] = None


@router.post("/chat")
def chat(req: ChatReq):
    global _agent
    if _agent is None:
        _agent = ResearchAgent(get_registry(), get_store())
    if not req.messages or req.messages[-1].get("role") != "user":
        raise HTTPException(400, "Last message must be from the user")
    tid = req.thread_id or uuid.uuid4().hex
    store = get_store()
    store.log_message(tid, "user", req.messages[-1]["content"])
    try:
        res = _agent.chat(req.messages[-20:])
    except Exception as e:
        raise HTTPException(502, f"AI request failed: {type(e).__name__}: {e}")
    store.log_message(tid, "assistant", res["answer"], {"tool_calls": res["tool_calls"], "ungrounded": res["ungrounded_numbers"]})
    return {**res, "thread_id": tid}
