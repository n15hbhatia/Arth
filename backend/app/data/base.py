"""Source adapter interface. New providers implement this and register in registry.py."""
from __future__ import annotations

from abc import ABC
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from app.models import CompanyData, Fund, MacroSnapshot, PriceBar


class AdapterUnavailable(Exception):
    """Raised when an adapter is not configured or its upstream fails."""


class SourceAdapter(ABC):
    name: str = "base"
    label: str = "Base adapter"
    priority: int = 100           # lower = preferred
    provides: set[str] = set()    # subset of {"fundamentals","prices","funds","macro","universe"}

    def status(self) -> dict:
        return {"name": self.name, "label": self.label, "available": self.available(),
                "provides": sorted(self.provides), "priority": self.priority, "notes": self.notes()}

    def available(self) -> bool:
        return True

    def notes(self) -> str:
        return ""

    # Optional capabilities — adapters override what they provide.
    def list_symbols(self) -> list[str]:
        return []

    def get_company(self, symbol: str) -> Optional[CompanyData]:
        return None

    def get_prices(self, symbol: str, start: date, end: date) -> list[PriceBar]:
        raise AdapterUnavailable(f"{self.name} does not provide prices")

    def list_funds(self) -> list[Fund]:
        return []

    def get_fund(self, code: str) -> Optional[Fund]:
        return None

    def get_macro(self) -> Optional[MacroSnapshot]:
        return None

    def get_index(self, name: str) -> list[PriceBar]:
        return []


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def trading_days_between(a: date, b: date) -> int:
    """Approximate weekdays between two dates (exchange holidays ignored)."""
    if b < a:
        a, b = b, a
    days, d = 0, a
    while d < b:
        d += timedelta(days=1)
        if d.weekday() < 5:
            days += 1
    return days
