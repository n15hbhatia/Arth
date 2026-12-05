"""Scheduled refresh jobs. Run with cron / a scheduler, e.g.:

  30 23 * * 1-5  cd backend && python -m app.workers.refresh amfi       # after AMFI publishes NAVs
  0  18 * * 1-5  cd backend && python -m app.workers.refresh watchlist  # post-close alert check
"""
from __future__ import annotations

import sys

from app.data.base import AdapterUnavailable
from app.data.registry import get_registry
from app.db.store import get_store


def refresh_amfi() -> None:
    a = get_registry().by_name("amfi")
    try:
        n = a.refresh()
        get_store().audit("amfi_refresh", {"schemes": n})
        print(f"AMFI: {n} schemes")
    except AdapterUnavailable as e:
        get_store().audit("amfi_refresh_failed", {"error": str(e)})
        print(f"AMFI refresh failed: {e}", file=sys.stderr)
        sys.exit(1)


def check_watchlist() -> None:
    from app.api.routes import get_watchlist
    for w in get_watchlist():
        if w.get("alerts"):
            get_store().audit("watchlist_alert", {"symbol": w["symbol"], "alerts": w["alerts"]})
            print(w["symbol"], w["alerts"])


if __name__ == "__main__":
    job = sys.argv[1] if len(sys.argv) > 1 else ""
    {"amfi": refresh_amfi, "watchlist": check_watchlist}.get(job, lambda: print("jobs: amfi | watchlist"))()
