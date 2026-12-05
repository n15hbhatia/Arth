"""Zerodha Kite Connect adapter — licensed live and historical prices.

Requires the paid "Connect" plan (the free "Personal" plan has NO market data).
Set KITE_API_KEY and KITE_ACCESS_TOKEN (the access token is issued daily via Kite's login flow).
Data is for your personal use; redistributing it breaches exchange data-vending policy.
"""
from __future__ import annotations

import csv
import io
from datetime import date, datetime
from typing import Optional

import httpx

from app.data.base import AdapterUnavailable, SourceAdapter
from app.models import PriceBar

BASE = "https://api.kite.trade"


class KiteAdapter(SourceAdapter):
    name = "kite"
    label = "Zerodha Kite Connect (licensed prices)"
    priority = 5
    provides = {"prices"}

    def __init__(self, api_key: Optional[str], access_token: Optional[str]):
        self.api_key, self.token = api_key, access_token
        self._tokens: dict[str, int] = {}

    def available(self) -> bool:
        return bool(self.api_key and self.token)

    def notes(self) -> str:
        return ("Configured." if self.available() else
                "Not configured. Needs a paid Kite Connect plan (₹500/month per key at last check) — set KITE_API_KEY and KITE_ACCESS_TOKEN.")

    def _headers(self):
        if not self.available():
            raise AdapterUnavailable("Kite Connect is not configured")
        return {"X-Kite-Version": "3", "Authorization": f"token {self.api_key}:{self.token}"}

    def _instrument_token(self, symbol: str, exchange: str = "NSE") -> int:
        if not self._tokens:
            r = httpx.get(f"{BASE}/instruments/{exchange}", headers=self._headers(), timeout=30)
            r.raise_for_status()
            for row in csv.DictReader(io.StringIO(r.text)):
                if row.get("segment") == exchange:
                    self._tokens[row["tradingsymbol"]] = int(row["instrument_token"])
        if symbol not in self._tokens:
            raise AdapterUnavailable(f"Unknown symbol on {exchange}: {symbol}")
        return self._tokens[symbol]

    def quote(self, symbol: str, exchange: str = "NSE") -> dict:
        r = httpx.get(f"{BASE}/quote", params={"i": f"{exchange}:{symbol}"}, headers=self._headers(), timeout=10)
        r.raise_for_status()
        return r.json()["data"][f"{exchange}:{symbol}"]

    def get_prices(self, symbol: str, start: date, end: date) -> list[PriceBar]:
        tok = self._instrument_token(symbol)
        r = httpx.get(f"{BASE}/instruments/historical/{tok}/day",
                      params={"from": f"{start} 00:00:00", "to": f"{end} 23:59:59"}, headers=self._headers(), timeout=30)
        r.raise_for_status()
        out = []
        for c in r.json()["data"]["candles"]:
            ts = datetime.fromisoformat(c[0]).date()
            out.append(PriceBar(d=ts, o=c[1], h=c[2], l=c[3], c=c[4], v=c[5]))
        return out
