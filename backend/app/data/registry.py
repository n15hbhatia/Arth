"""Routes data requests to the highest-priority adapter that can serve them."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from app.config import settings
from app.data.amfi import AmfiAdapter
from app.data.base import AdapterUnavailable, SourceAdapter, now_utc
from app.data.demo import DemoAdapter
from app.data.kite import KiteAdapter
from app.data.screener_export import ScreenerExportAdapter
from app.models import CompanyData, DataPoint, Freshness, Fund, MacroSnapshot, PriceBar, Source


class DataRegistry:
    def __init__(self, adapters: list[SourceAdapter]):
        self.adapters = sorted(adapters, key=lambda a: a.priority)
        self._source_index: dict[str, Source] = {}

    def by_name(self, name: str) -> Optional[SourceAdapter]:
        return next((a for a in self.adapters if a.name == name), None)

    def _with(self, capability: str) -> list[SourceAdapter]:
        return [a for a in self.adapters if capability in a.provides and (a.available() or a.name == "demo")]

    def status(self) -> list[dict]:
        return [a.status() for a in self.adapters]

    def register_sources(self, sources: list[Source]):
        for s in sources:
            self._source_index[s.id] = s

    def source(self, sid: str) -> Optional[Source]:
        return self._source_index.get(sid)

    def list_symbols(self) -> list[dict]:
        seen, out = set(), []
        for a in self._with("fundamentals"):
            for s in a.list_symbols():
                if s in seen:
                    continue
                c = a.get_company(s)
                if c:
                    seen.add(s)
                    out.append({"symbol": c.symbol, "name": c.name, "sector": c.sector, "industry": c.industry,
                                "adapter": a.name, "synthetic": a.name == "demo"})
        return out

    def get_company(self, symbol: str) -> Optional[CompanyData]:
        symbol = symbol.upper().strip()
        for a in self._with("fundamentals"):
            c = a.get_company(symbol)
            if not c:
                continue
            synthetic = a.name == "demo"
            if not synthetic:
                c = self._attach_prices(c)
            self.register_sources(c.sources)
            return c
        return None

    def _attach_prices(self, c: CompanyData) -> CompanyData:
        for a in self._with("prices"):
            if a.name == "demo":
                continue
            try:
                end = date.today()
                bars = a.get_prices(c.symbol, end - timedelta(days=800), end)
            except AdapterUnavailable:
                continue
            except Exception:
                continue
            if bars:
                src = Source(id=f"{a.name}-{c.symbol}", adapter=a.name, label=a.label, retrieved_at=now_utc(),
                             reporting_period=f"to {bars[-1].d}", freshness=Freshness.eod)
                c.price_history = bars
                c.price = DataPoint(value=bars[-1].c, source_id=src.id, as_of=now_utc(), period=str(bars[-1].d),
                                    freshness=Freshness.eod)
                c.price_source_id = src.id
                c.sources.append(src)
                break
        return c

    def get_index(self, name: str = "NIFTY 50") -> tuple[list[PriceBar], Optional[Source]]:
        demo = self.by_name("demo")
        if demo and settings.demo_mode:
            return demo.get_index(name), DemoAdapter.sources()[1]
        return [], None

    def list_funds(self) -> list[Fund]:
        out, seen = [], set()
        for a in self._with("funds"):
            if a.name == "demo" and not settings.demo_mode:
                continue
            for f in a.list_funds():
                if f.scheme_code not in seen:
                    seen.add(f.scheme_code)
                    out.append(f)
        return out

    def get_fund(self, code: str) -> Optional[Fund]:
        for a in self._with("funds"):
            f = a.get_fund(code)
            if f:
                return f
        return None

    def get_macro(self) -> Optional[MacroSnapshot]:
        for a in self._with("macro"):
            m = a.get_macro()
            if m:
                return m
        return None


def build_registry() -> DataRegistry:
    adapters: list[SourceAdapter] = [
        KiteAdapter(settings.kite_api_key, settings.kite_access_token),
        ScreenerExportAdapter(f"{settings.upload_dir}/screener"),
        AmfiAdapter(settings.amfi_nav_url),
    ]
    if settings.demo_mode:
        adapters.append(DemoAdapter())
    reg = DataRegistry(adapters)
    if settings.demo_mode:
        reg.register_sources(DemoAdapter.sources())
    return reg


_registry: Optional[DataRegistry] = None


def get_registry() -> DataRegistry:
    global _registry
    if _registry is None:
        _registry = build_registry()
    return _registry
