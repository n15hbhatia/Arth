"""Settings read from environment variables. Never hardcode keys."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _f(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    anthropic_api_key: str | None = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY"))
    claude_model: str = field(default_factory=lambda: os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5"))
    database_url: str = field(default_factory=lambda: os.getenv("DATABASE_URL", "sqlite:///./arth.db"))
    redis_url: str | None = field(default_factory=lambda: os.getenv("REDIS_URL"))
    demo_mode: bool = field(default_factory=lambda: os.getenv("ARTH_DEMO_MODE", "true").lower() == "true")
    kite_api_key: str | None = field(default_factory=lambda: os.getenv("KITE_API_KEY"))
    kite_access_token: str | None = field(default_factory=lambda: os.getenv("KITE_ACCESS_TOKEN"))
    amfi_nav_url: str = field(default_factory=lambda: os.getenv("AMFI_NAV_URL", "https://portal.amfiindia.com/spages/NAVAll.txt"))
    upload_dir: str = field(default_factory=lambda: os.getenv("ARTH_UPLOAD_DIR", "./uploads"))
    cors_origins: str = field(default_factory=lambda: os.getenv("CORS_ORIGINS", "http://localhost:3000"))
    # Valuation assumptions (labelled in every report)
    risk_free_rate: float = field(default_factory=lambda: _f("ARTH_RISK_FREE", 6.5))       # % ~10y G-sec
    equity_risk_premium: float = field(default_factory=lambda: _f("ARTH_ERP", 6.0))        # %
    aaa_yield: float = field(default_factory=lambda: _f("ARTH_AAA_YIELD", 7.5))            # % for Graham formula
    terminal_growth: float = field(default_factory=lambda: _f("ARTH_TERMINAL_G", 5.0))     # % nominal
    tax_rate: float = field(default_factory=lambda: _f("ARTH_TAX", 25.0))
    # Market-cap buckets (₹ crore). SEBI classifies by rank (top 100 / 101-250 / rest);
    # these thresholds are approximations — adjust to the latest AMFI list.
    largecap_min_cr: float = field(default_factory=lambda: _f("ARTH_LARGECAP_MIN", 100000))
    midcap_min_cr: float = field(default_factory=lambda: _f("ARTH_MIDCAP_MIN", 33000))


settings = Settings()
