"""Canonical data models. All money values are in ₹ crore unless noted; prices in ₹; shares in crore."""
from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class Freshness(str, Enum):
    realtime = "realtime"      # live exchange feed
    delayed = "delayed"        # intraday but delayed (e.g. 15 min)
    eod = "eod"                # end-of-day close / NAV
    periodic = "periodic"      # quarterly / annual filings
    stale = "stale"            # older than its expected refresh window
    synthetic = "synthetic"    # demo data — fictitious, never real


class Source(BaseModel):
    id: str
    adapter: str
    label: str
    url: Optional[str] = None
    retrieved_at: datetime
    reporting_period: Optional[str] = None
    freshness: Freshness
    note: Optional[str] = None


class DataPoint(BaseModel):
    value: Optional[float]
    source_id: Optional[str] = None
    as_of: Optional[datetime] = None
    period: Optional[str] = None
    freshness: Optional[Freshness] = None


class AnnualRow(BaseModel):
    year: str                       # e.g. "FY2025" (period ending March)
    sales: float
    operating_profit: float         # EBITDA (excl. other income)
    other_income: float = 0.0
    depreciation: float = 0.0
    interest: float = 0.0
    pbt: float = 0.0
    tax: float = 0.0
    net_profit: float
    dividend: Optional[float] = None
    cfo: Optional[float] = None
    capex: Optional[float] = None   # positive number = cash spent
    total_debt: float = 0.0
    equity: float                   # share capital + reserves
    cash: float = 0.0
    total_assets: Optional[float] = None
    current_assets: Optional[float] = None
    current_liabilities: Optional[float] = None
    receivables: Optional[float] = None
    inventory: Optional[float] = None
    shares_cr: float                # shares outstanding, crore


class QuarterRow(BaseModel):
    period: str                     # e.g. "Sep 2025"
    sales: float
    operating_profit: float
    net_profit: float


class ShareholdingRow(BaseModel):
    period: str
    promoter: float
    fii: float
    dii: float
    public: float
    pledged: float = 0.0            # % of promoter holding pledged


class PriceBar(BaseModel):
    d: date
    o: float
    h: float
    l: float
    c: float
    v: float


class CompanyData(BaseModel):
    symbol: str
    name: str
    exchange: str = "NSE"
    sector: str
    industry: str
    is_financial: bool = False
    description: Optional[str] = None
    revenue_streams: list[str] = Field(default_factory=list)
    customers: Optional[str] = None
    moat_notes: Optional[str] = None
    tailwinds: list[str] = Field(default_factory=list)
    annual: list[AnnualRow] = Field(default_factory=list)
    quarterly: list[QuarterRow] = Field(default_factory=list)
    shareholding: list[ShareholdingRow] = Field(default_factory=list)
    price: Optional[DataPoint] = None
    price_history: list[PriceBar] = Field(default_factory=list)
    peers: list[str] = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list)
    fundamentals_source_id: Optional[str] = None
    price_source_id: Optional[str] = None


class Fund(BaseModel):
    scheme_code: str
    name: str
    amc: str
    category: str
    plan: str = "direct"
    option: str = "growth"
    benchmark: str
    expense_ratio: Optional[float] = None   # %
    aum_cr: Optional[float] = None
    manager: Optional[str] = None
    manager_since: Optional[int] = None
    turnover: Optional[float] = None        # %
    is_index: bool = False
    holdings: list[dict[str, Any]] = Field(default_factory=list)  # {symbol, name, weight, sector, mcap_bucket}
    nav_history: list[tuple[date, float]] = Field(default_factory=list)
    source_id: Optional[str] = None


class Holding(BaseModel):
    id: Optional[int] = None
    kind: str                     # "stock" | "fund"
    identifier: str               # symbol or scheme_code
    qty: float
    avg_cost: float


class MacroSnapshot(BaseModel):
    as_of: str
    repo_rate: Optional[float] = None
    repo_trend: Optional[str] = None      # "easing" | "tightening" | "hold"
    cpi: Optional[float] = None
    gdp_growth: Optional[float] = None
    usd_inr: Optional[float] = None
    brent: Optional[float] = None
    fii_flow_month_cr: Optional[float] = None
    dii_flow_month_cr: Optional[float] = None
    source_id: Optional[str] = None
