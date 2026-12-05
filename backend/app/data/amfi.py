"""AMFI NAV adapter — public end-of-day NAV file (semicolon-delimited).

Format: header "Scheme Code;ISIN Div Payout/ ISIN Growth;ISIN Div Reinvestment;Scheme Name;Net Asset Value;Date",
interleaved with category lines ("Open Ended Schemes(Equity Scheme - Flexi Cap Fund)") and AMC name lines.
NAVs are end-of-day values, published after the valuation day — never real-time.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Optional

import httpx

from app.data.base import AdapterUnavailable, SourceAdapter
from app.models import Freshness, Fund, Source

CAT_RE = re.compile(r"^(Open|Close|Interval) Ended Schemes\s*\((.+)\)\s*$", re.I)


def parse_navall(text: str) -> list[dict]:
    out, category, amc = [], None, None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.lower().startswith("scheme code"):
            continue
        m = CAT_RE.match(line)
        if m:
            category = m.group(2).strip()
            continue
        parts = line.split(";")
        if len(parts) < 6:
            amc = line          # AMC header line
            continue
        code, isin1, isin2, name, nav, dt = [p.strip() for p in parts[:6]]
        try:
            navf = float(nav)
            d = datetime.strptime(dt, "%d-%b-%Y").date()
        except ValueError:
            continue            # "N.A." NAVs etc.
        low = name.lower()
        out.append({"scheme_code": code, "isin_growth": isin1 if isin1 != "-" else None, "name": name, "nav": navf,
                    "date": d, "category": category, "amc": amc,
                    "plan": "direct" if "direct" in low else "regular",
                    "option": "idcw" if ("idcw" in low or "dividend" in low) else "growth"})
    return out


def category_short(cat: str | None) -> str:
    if not cat:
        return "Unknown"
    m = re.search(r"-\s*(.+)$", cat)
    return (m.group(1) if m else cat).replace(" Fund", "").strip()


class AmfiAdapter(SourceAdapter):
    name = "amfi"
    label = "AMFI — daily NAV (public, end-of-day)"
    priority = 20
    provides = {"funds"}

    def __init__(self, url: str):
        self.url = url
        self._cache: list[dict] = []
        self._fetched: Optional[datetime] = None
        self._error: Optional[str] = None

    def notes(self) -> str:
        if self._error:
            return f"Last fetch failed: {self._error}"
        return f"{len(self._cache)} schemes cached" if self._cache else "Not yet fetched (runs in the daily worker)."

    def available(self) -> bool:
        return bool(self._cache)

    def refresh(self, timeout: float = 20.0) -> int:
        try:
            r = httpx.get(self.url, timeout=timeout, follow_redirects=True)
            r.raise_for_status()
            self._cache = parse_navall(r.text)
            self._fetched = datetime.now(timezone.utc)
            self._error = None
            return len(self._cache)
        except Exception as e:  # network/DNS/HTTP errors
            self._error = f"{type(e).__name__}: {e}"[:200]
            raise AdapterUnavailable(self._error) from e

    def load_text(self, text: str) -> int:
        self._cache = parse_navall(text)
        self._fetched = datetime.now(timezone.utc)
        return len(self._cache)

    def source(self) -> Source:
        latest = max((r["date"] for r in self._cache), default=None)
        return Source(id="amfi-navall", adapter="amfi", label="AMFI NAVAll.txt", url=self.url,
                      retrieved_at=self._fetched or datetime.now(timezone.utc),
                      reporting_period=f"NAV date {latest}" if latest else None, freshness=Freshness.eod)

    def list_funds(self) -> list[Fund]:
        # AMFI gives latest NAV only; history needs the NAV-history endpoint (≤90 days per request),
        # backfilled by the worker into the fund_nav table.
        return [Fund(scheme_code=r["scheme_code"], name=r["name"], amc=r["amc"] or "", category=category_short(r["category"]),
                     plan=r["plan"], option=r["option"], benchmark="(see scheme factsheet)",
                     nav_history=[(r["date"], r["nav"])], source_id="amfi-navall",
                     is_index="index" in r["name"].lower() or "etf" in r["name"].lower())
                for r in self._cache]

    def get_fund(self, code: str):
        return next((f for f in self.list_funds() if f.scheme_code == code), None)
