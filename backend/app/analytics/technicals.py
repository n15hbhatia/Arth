"""Technical indicators and short-term setups. Technical signals are NOT fundamental theses."""
from __future__ import annotations

from datetime import date
from typing import Optional

import numpy as np

from app.data.base import trading_days_between
from app.models import Freshness, PriceBar

MAX_STALE_TRADING_DAYS = 3


def sma(x: np.ndarray, n: int) -> np.ndarray:
    out = np.full(len(x), np.nan)
    if len(x) >= n:
        c = np.cumsum(np.insert(x, 0, 0.0))
        out[n - 1:] = (c[n:] - c[:-n]) / n
    return out


def ema(x: np.ndarray, n: int) -> np.ndarray:
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    k = 2 / (n + 1)
    out[n - 1] = x[:n].mean()
    for i in range(n, len(x)):
        out[i] = x[i] * k + out[i - 1] * (1 - k)
    return out


def rsi(x: np.ndarray, n: int = 14) -> np.ndarray:
    """Wilder's RSI."""
    out = np.full(len(x), np.nan)
    if len(x) <= n:
        return out
    d = np.diff(x)
    gain, loss = np.where(d > 0, d, 0.0), np.where(d < 0, -d, 0.0)
    ag, al = gain[:n].mean(), loss[:n].mean()
    out[n] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    for i in range(n + 1, len(x)):
        ag = (ag * (n - 1) + gain[i - 1]) / n
        al = (al * (n - 1) + loss[i - 1]) / n
        out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return out


def macd(x: np.ndarray, fast=12, slow=26, signal=9):
    line = ema(x, fast) - ema(x, slow)
    valid = ~np.isnan(line)
    sig = np.full(len(x), np.nan)
    if valid.sum() >= signal:
        start = np.argmax(valid)
        sig[start:] = ema(line[start:], signal)
    return line, sig, line - sig


def atr(h: np.ndarray, l: np.ndarray, c: np.ndarray, n: int = 14) -> np.ndarray:
    prev = np.roll(c, 1)
    prev[0] = c[0]
    tr = np.maximum(h - l, np.maximum(abs(h - prev), abs(l - prev)))
    out = np.full(len(c), np.nan)
    if len(c) > n:
        out[n - 1] = tr[:n].mean()
        for i in range(n, len(c)):
            out[i] = (out[i - 1] * (n - 1) + tr[i]) / n
    return out


def swing_levels(h: np.ndarray, l: np.ndarray, window: int = 5, lookback: int = 120) -> tuple[list[float], list[float]]:
    hs, ls = h[-lookback:], l[-lookback:]
    res, sup = [], []
    for i in range(window, len(hs) - window):
        if hs[i] == hs[i - window:i + window + 1].max():
            res.append(float(hs[i]))
        if ls[i] == ls[i - window:i + window + 1].min():
            sup.append(float(ls[i]))
    return sorted(set(round(s, 2) for s in sup)), sorted(set(round(r, 2) for r in res))


def freshness_check(bars: list[PriceBar], freshness: Optional[Freshness], today: Optional[date] = None) -> tuple[bool, str]:
    """Short-term setups need recent, non-synthetic prices."""
    if not bars:
        return False, "No price history available."
    if freshness == Freshness.synthetic:
        return False, "Prices are synthetic demo data. Arth won't generate trade levels from them."
    if freshness == Freshness.stale:
        return False, "Price data is marked stale."
    lag = trading_days_between(bars[-1].d, today or date.today())
    if lag > MAX_STALE_TRADING_DAYS:
        return False, f"Last price bar is {lag} trading days old ({bars[-1].d}). Setups need data ≤{MAX_STALE_TRADING_DAYS} days old."
    return True, "ok"


def analyze(bars: list[PriceBar], freshness: Optional[Freshness] = None, benchmark: Optional[list[PriceBar]] = None,
            today: Optional[date] = None, allow_setup: bool = True) -> dict:
    if len(bars) < 60:
        return {"available": False, "reason": "Need at least 60 daily bars."}
    c = np.array([b.c for b in bars], float)
    h = np.array([b.h for b in bars], float)
    l = np.array([b.l for b in bars], float)
    v = np.array([b.v for b in bars], float)
    s20, s50, s200 = sma(c, 20), sma(c, 50), sma(c, 200)
    r = rsi(c)
    ml, ms, mh = macd(c)
    a = atr(h, l, c)
    rets = np.diff(np.log(c))
    vol_ann = float(rets[-252:].std() * np.sqrt(252) * 100)
    sup, res = swing_levels(h, l)
    last = float(c[-1])

    def at(arr):
        x = arr[-1]
        return None if np.isnan(x) else round(float(x), 2)

    mom_12_1 = float(c[-21] / c[-252] - 1) * 100 if len(c) >= 252 else None
    mom_3m = float(c[-1] / c[-63] - 1) * 100 if len(c) >= 63 else None
    rs = None
    if benchmark and len(benchmark) >= 63:
        bc = np.array([b.c for b in benchmark], float)
        rs = round(((c[-1] / c[-63]) / (bc[-1] / bc[-63]) - 1) * 100, 2)
    vol_ratio = float(v[-20:].mean() / v[-120:].mean()) if v[-120:].mean() > 0 else None

    trend = "up" if (at(s50) and at(s200) and last > s50[-1] > s200[-1]) else \
            "down" if (at(s50) and at(s200) and last < s50[-1] < s200[-1]) else "sideways"
    out = {
        "available": True, "last_close": round(last, 2), "last_date": str(bars[-1].d),
        "sma20": at(s20), "sma50": at(s50), "sma200": at(s200), "rsi14": at(r),
        "macd": at(ml), "macd_signal": at(ms), "macd_hist": at(mh), "atr14": at(a),
        "volatility_ann_pct": round(vol_ann, 2), "momentum_12_1_pct": round(mom_12_1, 2) if mom_12_1 is not None else None,
        "momentum_3m_pct": round(mom_3m, 2) if mom_3m is not None else None, "relative_strength_3m_pct": rs,
        "volume_ratio_20_120": round(vol_ratio, 2) if vol_ratio else None,
        "high_52w": round(float(h[-252:].max()), 2), "low_52w": round(float(l[-252:].min()), 2),
        "supports": [s for s in sup if s < last][-3:], "resistances": [x for x in res if x > last][:3],
        "trend": trend, "series": [{"d": str(b.d), "c": b.c, "sma50": None if np.isnan(s50[i]) else round(float(s50[i]), 2),
                                     "sma200": None if np.isnan(s200[i]) else round(float(s200[i]), 2)}
                                    for i, b in enumerate(bars)][-260:],
    }

    ok, reason = freshness_check(bars, freshness, today)
    out["setup_allowed"] = ok and allow_setup
    out["setup_block_reason"] = None if ok else reason
    if ok and allow_setup and out["atr14"]:
        out["setup"] = build_setup(out)
    return out


def build_setup(t: dict) -> dict:
    """Rule-based swing setup. Entry zone near support/ATR, stop beyond structure, targets at resistance / R-multiples."""
    last, atr_ = t["last_close"], t["atr14"]
    support = t["supports"][-1] if t["supports"] else last - 2 * atr_
    entry_hi = last
    entry_lo = round(max(support, last - atr_), 2)
    stop = round(min(support, entry_lo) - 1.0 * atr_, 2)
    risk = entry_hi - stop
    targets = [x for x in t["resistances"] if x > entry_hi][:2]
    if not targets:
        targets = [round(entry_hi + 2 * risk, 2), round(entry_hi + 3 * risk, 2)]
    rr = round((targets[0] - entry_hi) / risk, 2) if risk > 0 else None
    quality = []
    if t["trend"] == "up":
        quality.append("Price above 50 & 200 DMA (uptrend).")
    elif t["trend"] == "down":
        quality.append("Downtrend: long setups are counter-trend. Higher failure risk.")
    if t["rsi14"] and t["rsi14"] > 70:
        quality.append(f"RSI {t['rsi14']} is overbought. Chasing raises risk.")
    if t["macd_hist"] and t["macd_hist"] > 0:
        quality.append("MACD histogram positive (momentum improving).")
    if rr is not None and rr < 1.5:
        quality.append(f"Reward/risk {rr} is below 1.5. Setup isn't attractive.")
    return {"type": "swing (1–12 weeks)", "entry_zone": [entry_lo, entry_hi], "stop_loss": stop,
            "targets": targets, "risk_reward": rr, "notes": quality,
            "invalidation": f"Daily close below {stop}, or a break of the 50 DMA with rising volume.",
            "disclaimer": "Technical setup only. Not a view on business value. Position-size so a stop-out costs ≤1–2% of capital."}
