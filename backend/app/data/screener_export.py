"""Screener.in export adapter.

Screener.in does NOT offer a public API. Premium users can:
  • export a company's financials to Excel (the workbook's "Data Sheet" tab), and
  • export screen results to CSV.
This adapter parses files YOU export from your own account and upload to Arth.
It never logs in, scrapes, or calls screener.in. Exported data is for your personal
research; check Screener's terms before redistributing anything derived from it.

The Data Sheet layout is parsed by row labels (column A), not fixed positions, so small
layout changes are tolerated. Validate against a fresh export if Screener changes format.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Optional

from openpyxl import load_workbook

from app.data.base import SourceAdapter
from app.models import AnnualRow, CompanyData, DataPoint, Freshness, QuarterRow, Source


class ScreenerParseError(ValueError):
    pass


def _num(v: Any) -> Optional[float]:
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).replace(",", "").strip())
    except ValueError:
        return None


def _label(v: Any) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip().lower().rstrip(":")


def _period(v: Any) -> Optional[str]:
    if isinstance(v, (datetime, date)):
        return v.strftime("%b %Y")
    if v:
        return str(v)
    return None


SECTIONS = {"profit & loss": "pl", "quarters": "q", "balance sheet": "bs", "cash flow": "cf", "price": "px",
            "derived": "derived", "meta": "meta"}


def parse_data_sheet(content: bytes, filename: str = "upload.xlsx") -> CompanyData:
    wb = load_workbook(io.BytesIO(content), data_only=True, read_only=True)
    ws = None
    for name in wb.sheetnames:
        if name.strip().lower() == "data sheet":
            ws = wb[name]
    if ws is None:
        raise ScreenerParseError("No 'Data Sheet' tab found — is this a Screener.in company export?")

    section = None
    rows: dict[str, dict[str, list]] = {k: {} for k in SECTIONS.values()}
    meta: dict[str, Any] = {}
    for r in ws.iter_rows(values_only=True):
        if not r or r[0] is None:
            continue
        lab = _label(r[0])
        if lab in SECTIONS:
            section = SECTIONS[lab]
            continue
        if section == "meta" or (section is None and len(r) > 1):
            meta[lab] = r[1] if len(r) > 1 else None
            continue
        if section:
            rows[section][lab] = list(r[1:])

    def get(sec: str, *names: str) -> list:
        for n in names:
            if n in rows[sec]:
                return rows[sec][n]
        return []

    dates = get("pl", "report date")
    if not dates:
        raise ScreenerParseError("Could not find 'Report Date' row in PROFIT & LOSS section.")
    idx = [i for i, d in enumerate(dates) if d is not None]

    def col(sec, *names):
        vals = get(sec, *names)
        return [(_num(vals[i]) if i < len(vals) else None) for i in idx]

    sales = col("pl", "sales")
    other_inc = col("pl", "other income")
    dep = col("pl", "depreciation")
    interest = col("pl", "interest")
    pbt = col("pl", "profit before tax")
    tax = col("pl", "tax")
    npf = col("pl", "net profit")
    div = col("pl", "dividend amount")
    eq_cap = col("bs", "equity share capital")
    reserves = col("bs", "reserves")
    borrow = col("bs", "borrowings")
    net_block = col("bs", "net block")
    cwip = col("bs", "capital work in progress")
    recv = col("bs", "receivables")
    inv = col("bs", "inventory")
    cash = col("bs", "cash & bank", "cash and bank")
    total = col("bs", "total")
    shares = col("bs", "no. of equity shares")
    adj_shares = col("derived", "adjusted equity shares in cr")
    cfo = col("cf", "cash from operating activity")

    annual: list[AnnualRow] = []
    prev_fixed = None
    for k, i in enumerate(idx):
        d = dates[i]
        year = f"FY{d.year}" if isinstance(d, (date, datetime)) else str(d)
        s = sales[k] or 0.0
        p = pbt[k] or 0.0
        op = p + (interest[k] or 0) + (dep[k] or 0) - (other_inc[k] or 0)
        fixed = (net_block[k] or 0) + (cwip[k] or 0)
        # Capex is not reported directly in the Data Sheet; estimate = Δ(net block + CWIP) + depreciation.
        capex = (fixed - prev_fixed + (dep[k] or 0)) if prev_fixed is not None else None
        prev_fixed = fixed
        sh = adj_shares[k] if adj_shares and adj_shares[k] else ((shares[k] or 0) / 1e7 if shares[k] else None)
        annual.append(AnnualRow(
            year=year, sales=s, operating_profit=op, other_income=other_inc[k] or 0, depreciation=dep[k] or 0,
            interest=interest[k] or 0, pbt=p, tax=tax[k] or 0, net_profit=npf[k] or 0, dividend=div[k],
            cfo=cfo[k], capex=capex, total_debt=borrow[k] or 0, equity=(eq_cap[k] or 0) + (reserves[k] or 0),
            cash=cash[k] or 0, total_assets=total[k], receivables=recv[k], inventory=inv[k], shares_cr=sh or 0))

    q_dates = get("q", "report date")
    q_sales, q_np = get("q", "sales"), get("q", "net profit")
    q_op = get("q", "operating profit")
    quarterly = []
    for i, d in enumerate(q_dates):
        if d is None or i >= len(q_sales) or _num(q_sales[i]) is None:
            continue
        quarterly.append(QuarterRow(period=_period(d) or "", sales=_num(q_sales[i]) or 0,
                                    operating_profit=_num(q_op[i]) if i < len(q_op) and _num(q_op[i]) is not None else 0,
                                    net_profit=_num(q_np[i]) if i < len(q_np) else 0))

    name = str(meta.get("company name") or Path(filename).stem)
    price = _num(meta.get("current price"))
    checksum = hashlib.sha256(content).hexdigest()[:12]
    now = datetime.now(timezone.utc)
    src = Source(id=f"screener-{checksum}", adapter="screener_export", label=f"Screener.in export: {filename}",
                 url="https://www.screener.in/", retrieved_at=now,
                 reporting_period=f"{annual[0].year}–{annual[-1].year}" if annual else None,
                 freshness=Freshness.periodic,
                 note="User-uploaded export from a Screener.in account. Capex is estimated from fixed-asset changes.")
    symbol = re.sub(r"[^A-Z0-9]", "", name.upper())[:12] or "UPLOAD"
    return CompanyData(
        symbol=symbol, name=name, sector="Unclassified", industry="Unclassified", annual=annual, quarterly=quarterly,
        price=DataPoint(value=price, source_id=src.id, as_of=now, freshness=Freshness.stale,
                        period="price at time of export") if price else None,
        sources=[src], fundamentals_source_id=src.id, price_source_id=src.id if price else None)


SCREEN_COLUMN_MAP = {
    "name": "name", "nse code": "symbol", "bse code": "bse_code", "industry": "industry",
    "current price": "price", "market capitalization": "mcap", "price to earning": "pe", "p/e": "pe",
    "return on capital employed": "roce", "roce": "roce", "debt to equity": "de",
    "sales growth 5years": "rev_cagr_5", "profit growth 5years": "profit_cagr_5",
    "peg ratio": "peg", "dividend yield": "div_yield", "price to book value": "pb",
    "promoter holding": "promoter", "pledged percentage": "pledged", "return on equity": "roe",
    "opm": "opm", "free cash flow 3years": "fcf_3y",
}


def parse_screen_csv(content: bytes, filename: str = "screen.csv") -> tuple[list[dict], Source]:
    text = content.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    out = []
    for row in reader:
        rec: dict[str, Any] = {}
        for k, v in row.items():
            key = SCREEN_COLUMN_MAP.get(_label(k).replace(" rs.cr.", "").replace(" %", "").strip())
            if not key:
                continue
            rec[key] = v if key in ("name", "symbol", "industry", "bse_code") else _num(v)
        if rec.get("name"):
            rec.setdefault("symbol", rec.get("bse_code") or rec["name"][:12].upper())
            out.append(rec)
    checksum = hashlib.sha256(content).hexdigest()[:12]
    src = Source(id=f"screen-{checksum}", adapter="screener_export", label=f"Screener.in screen export: {filename}",
                 url="https://www.screener.in/", retrieved_at=datetime.now(timezone.utc),
                 freshness=Freshness.eod, note="Snapshot at export time; ratios age daily.")
    for r in out:
        r["source_id"] = src.id
    return out, src


class ScreenerExportAdapter(SourceAdapter):
    """Serves companies parsed from uploaded Screener exports, persisted as JSON on disk."""
    name = "screener_export"
    label = "Screener.in exports (uploaded by you)"
    priority = 10
    provides = {"fundamentals", "universe"}

    def __init__(self, store_dir: str):
        self.dir = Path(store_dir)
        self.dir.mkdir(parents=True, exist_ok=True)

    def notes(self) -> str:
        n = len(self.list_symbols())
        return (f"{n} company export(s) loaded. Screener has no public API; export from your premium account "
                "and upload. Arth does not scrape or log in.")

    def available(self) -> bool:
        return bool(self.list_symbols())

    def ingest_company(self, content: bytes, filename: str, symbol: str | None = None,
                       sector: str | None = None, industry: str | None = None) -> CompanyData:
        c = parse_data_sheet(content, filename)
        if symbol:
            c.symbol = symbol.upper()
        if sector:
            c.sector = sector
        if industry:
            c.industry = industry
        (self.dir / f"{c.symbol}.json").write_text(c.model_dump_json())
        return c

    def ingest_screen(self, content: bytes, filename: str) -> list[dict]:
        rows, src = parse_screen_csv(content, filename)
        (self.dir / "_universe.json").write_text(json.dumps({"source": src.model_dump(mode="json"), "rows": rows}))
        return rows

    def list_symbols(self) -> list[str]:
        return sorted(p.stem for p in self.dir.glob("*.json") if not p.stem.startswith("_"))

    def get_company(self, symbol: str):
        p = self.dir / f"{symbol.upper()}.json"
        return CompanyData.model_validate_json(p.read_text()) if p.exists() else None

    def universe(self) -> tuple[list[dict], Source | None]:
        p = self.dir / "_universe.json"
        if not p.exists():
            return [], None
        d = json.loads(p.read_text())
        return d["rows"], Source.model_validate(d["source"])
