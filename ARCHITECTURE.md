# Arth — AI Investment Research Platform for Indian Markets

## Architecture and implementation plan (Phase 1)

> Arth is a research tool, not investment advice. It doesn't predict prices, and every figure it shows carries its source, timestamp and reporting period.

---

## 1. System overview

```
┌──────────────────────────────────────────────────────────────────────────┐
│  FRONTEND  (Next.js 15 · React · TypeScript · Tailwind · Recharts)        │
│  Dashboard · AI Research · Stock Report · Screener · Opportunity Radar   │
│  Mutual Funds · Portfolio · Watchlist · Research Library                 │
│  Calls the backend only through /api/* (no keys in the browser)          │
└───────────────────────────────┬──────────────────────────────────────────┘
                                │ REST / JSON
┌───────────────────────────────▼──────────────────────────────────────────┐
│  API LAYER  (FastAPI)  app/api/*                                          │
├────────────────────┬───────────────────────────┬─────────────────────────┤
│  AI LAYER          │  ANALYTICS ENGINES        │  PERSISTENCE            │
│  app/ai/           │  app/analytics/           │  app/db/                │
│  • ResearchAgent   │  • ratios.py              │  • PostgreSQL (prod)    │
│    (Claude, tool   │  • valuation.py           │  • SQLite (dev)         │
│    calling, multi- │  • frameworks.py (12)     │  • library, watchlist,  │
│    step)           │  • verdict.py             │    portfolio, audit log │
│  • Critic pass     │  • redflags.py            │  • Redis cache (opt.)   │
│    (counter-       │  • technicals.py          │                         │
│    arguments)      │  • mutual_funds.py        │                         │
│  • tools.py        │  • portfolio.py           │                         │
│                    │  • screener.py            │                         │
├────────────────────┴───────────────────────────┴─────────────────────────┤
│  DATA LAYER  app/data/  — source adapter architecture                     │
│  Every value is a DataPoint{value, source, as_of, period, freshness}       │
│  ┌──────────────┐ ┌──────────────┐ ┌────────────┐ ┌───────────────────┐  │
│  │ScreenerExport│ │ AMFI NAV     │ │ KiteConnect│ │ Demo (synthetic,   │  │
│  │(user upload) │ │ (public EOD) │ │ (licensed) │ │ fictitious cos.)   │  │
│  └──────────────┘ └──────────────┘ └────────────┘ └───────────────────┘  │
│  Registry routes each request to the highest-priority available adapter  │
└──────────────────────────────────────────────────────────────────────────┘
        ▲ background workers (app/workers/refresh.py) on a schedule
```

The three layers are independent. Analytics engines are pure functions over typed models, so they take no network or AI calls and are unit-tested. The AI layer can only reach data through the same tools the UI uses, so it can't invent numbers it wasn't given.

---

## 2. Data access: what's actually permitted

| Source | Access | What we use it for | Limits |
|---|---|---|---|
| **Screener.in** | **No public API.** Premium users can export screen results to CSV and company data to Excel. | **Primary fundamentals source**, via the **ScreenerExportAdapter**: you export a company's Excel or a screen's CSV from your own account and upload it. | Manual or semi-manual. No scraping, no logging in on your behalf, no bypassing auth. For personal use only, so check Screener's terms before sharing any derived data. Fundamentals are refreshed after market hours, so they're end-of-day. |
| **AMFI** | Public NAV text files (`NAVAll.txt`, plus NAV history in windows of up to 90 days). | Mutual fund NAVs and NAV history. | End-of-day only. AMFI disclaims accuracy, so we cross-check against AMC factsheets. |
| **Zerodha Kite Connect** | Paid "Connect" plan, ₹500/month per API key, with live WebSocket and historical candles. The free "Personal" plan has **no** market data. | Live and historical prices, which the technical (short-term) mode needs. | Personal use only. Redistributing the data breaches exchange data-vending policy. |
| **NSE / BSE** | No free official API. Commercial licensing through NSE Data & Analytics / BSE. | Corporate filings and announcements (links), index data under licence. | Scraping nseindia.com breaches its terms and is unreliable. For multi-user deployment, use a licensed vendor. |
| **RBI / MOSPI / SEBI** | Public releases (DBIE, press releases, circulars). | Macro dashboard: repo rate, CPI, GDP, policy. | Release cadence varies. Each value is stored with its release date. |
| **Company IR / annual reports** | Public PDFs. | Ingested into the RAG knowledge base for business overview and management commentary. | Manual upload or URL ingestion. |

**Freshness rule (enforced in code):** each `DataPoint` has a `freshness` of `realtime | delayed | eod | periodic | stale | synthetic`. The short-term technical engine **refuses to produce entries or stops** unless the price series is `realtime`/`delayed`/`eod`, the last bar is within 3 trading days, and the series isn't `synthetic`.

**Demo mode:** the repo ships with a synthetic dataset of **fictitious companies** (names prefixed "Demo", e.g. `DEMOCONS`), so you can test every screen without a data subscription. Synthetic data is always labelled in the UI and in the AI's answers. Arth never shows made-up numbers for real companies.

---

## 3. Database schema (PostgreSQL)

See `backend/app/db/schema.sql`. Core tables:

- `companies(symbol PK, name, exchange, isin, sector, industry, mcap_bucket)`
- `financial_periods(symbol, period_end, period_type[annual|quarterly], statement, line_item, value, source_id, ingested_at)`: a long, narrow table so new line items don't need migrations
- `prices(symbol, ts, open, high, low, close, volume, source_id)`
- `shareholding(symbol, period_end, promoter, fii, dii, public, pledged_pct, source_id)`
- `mutual_funds(scheme_code PK, name, amc, category, plan[direct|regular], option[growth|idcw], benchmark, expense_ratio, aum_cr)`
- `fund_nav(scheme_code, nav_date, nav, source_id)`
- `fund_holdings(scheme_code, as_of, symbol, weight)`
- `sources(id PK, adapter, url_or_file, retrieved_at, reporting_period, freshness, checksum)`: **the audit trail**
- `research_reports(id, symbol, created_at, report_json, confidence, sources[])`
- `notes(id, symbol, body, created_at)` · `watchlist(symbol, added_at, alert_rules_json)`
- `holdings(id, kind[stock|fund], identifier, qty, avg_cost, bought_on)`
- `ai_messages(id, thread_id, role, content, tool_calls_json, created_at)`

---

## 4. Financial data pipeline

1. **Ingest:** adapters pull or parse data, then normalise to canonical line items (`sales`, `operating_profit`, `net_profit`, `cfo`, `capex`, `total_debt`, `equity`, …).
2. **Validate:** check units (₹ crore), sign conventions and gaps, and check that periods are monotonic. Cross-source checks flag differences of more than 2%.
3. **Stamp:** each row gets a `sources` record (adapter, file or URL, retrieved_at, reporting period, checksum).
4. **Store:** PostgreSQL, with hot reads cached in Redis (fundamentals 24h, NAV until the next EOD, quotes 15s).
5. **Compute:** analytics engines run on demand. Results include the input `source_ids` so every number can be traced.
6. **Schedule:** workers refresh AMFI NAV daily at about 23:30 IST, re-run watchlist alerts after market hours, and mark data `stale` past its expected refresh window.

---

## 5. AI agent architecture

```
User ─▶ ResearchAgent (Claude, tool use loop, ≤8 steps)
          tools: search_companies · get_company_report · run_screen ·
                 compare_companies · get_fund_report · compare_funds ·
                 analyze_portfolio · get_technicals · search_library
          │
          ├─▶ every tool result carries {data, sources[], freshness, warnings[]}
          │
          └─▶ Critic pass (second Claude call): "What is the strongest bear case /
               which framework disagrees / which numbers are stale or missing?"
               ─▶ merged into the final answer under "Counterpoints"
```

System prompt rules (see `app/ai/prompts.py`): cite each figure with its source tag, never compute figures without a tool, say "data unavailable" rather than guess, separate facts from interpretation, include a bear case, never promise returns, and say clearly whether a view is a technical signal or a fundamental thesis.

---

## 6. Investor framework engine

Each of the 12 frameworks is a function `(CompanyData, Metrics) → FrameworkScore{score|None, applicable, reasons[], inputs_used[]}`. Scores are built from explicit, documented rules (e.g. Graham: P/E × P/B < 22.5, current ratio > 1.5, 10-year positive earnings). When a framework doesn't fit, the score is `N/A` with a reason. Frameworks that depend on qualitative or macro context (Soros, Kamath) are scored only when a stated macro view or a documented input is available. Otherwise they're marked N/A and the AI covers them in prose. Arth doesn't attribute any proprietary formula to Nikhil Kamath. His lens is a set of questions drawn from themes he has discussed publicly, not a score formula.

---

## 7. Phases and status

| Phase | Deliverable | Status in this repo |
|---|---|---|
| 1 Architecture | This document, schema, adapter interfaces | ✅ |
| 2 Frontend | 9 pages, design system, dark/light | ✅ |
| 3 Financial intelligence | Ratios, valuation (DCF, reverse DCF, Graham, EPV), 12 frameworks, verdict, technicals, MF analytics, portfolio analytics, screener | ✅ |
| 4 AI | Claude tool-calling agent, critic pass, citations | ✅ (needs `ANTHROPIC_API_KEY`) |
| 5 Testing | pytest suite for calculations, freshness guards, missing data, adapter failures, the hallucination guard | ✅ |
| 6 Deployment | Docker Compose, env docs, DB setup | ✅ |

**Not in this version (next steps):** RAG over annual-report PDFs (interface stubbed in `app/ai/knowledge.py`), Kite Connect live wiring (adapter written, needs your key), Redis (optional; an in-process cache is used by default), auth for multi-user deployment.
