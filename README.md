# Arth: AI investment research for Indian markets

A research platform for NSE/BSE equities and Indian mutual funds. It combines a quantitative analytics engine (ratios, valuation, 12 investor frameworks, technicals, fund and portfolio analytics) with a Claude research agent that can only reach data through audited tools.

> **Research, not personalised investment advice.** Arth isn't SEBI-registered. It doesn't predict prices.

See **ARCHITECTURE.md** for the full design: data-access findings, schema, pipeline and agent design.

---

## What's in the box

| Area | Where | Notes |
|---|---|---|
| Source adapters | `backend/app/data/` | Screener.in export parser, AMFI NAV, Kite Connect, synthetic demo |
| Analytics | `backend/app/analytics/` | `ratios`, `valuation` (DCF, reverse DCF, Graham, EPV, justified P/B), `frameworks` (12), `redflags`, `verdict`, `technicals`, `mutual_funds`, `portfolio`, `screener` |
| AI | `backend/app/ai/` | Tool-calling agent, critic pass, numeric grounding check, offline fallback |
| API | `backend/app/api/routes.py` | REST endpoints for every page |
| Persistence | `backend/app/db/` | SQLAlchemy store (SQLite in dev, PostgreSQL in prod), plus `schema.sql` |
| Workers | `backend/app/workers/refresh.py` | AMFI daily refresh, watchlist alerts |
| Frontend | `frontend/app/` | Dashboard, AI Research, Stock report, Screener, Opportunity Radar, Mutual Funds, Portfolio, Watchlist, Library, Data Sources |
| Tests | `backend/tests/` | 41 tests: calculations, freshness guards, parsers, API failures, missing data, hallucination guard |

## Quick start (local)

```bash
# 1. Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env        # optional: add ANTHROPIC_API_KEY
export $(grep -v '^#' .env | xargs) ; export DATABASE_URL=sqlite:///./arth.db
uvicorn app.main:app --reload --port 8000
pytest -q                      # 41 tests

# 2. Frontend (new terminal)
cd frontend
npm install
BACKEND_URL=http://localhost:8000 npm run dev    # http://localhost:3000
```

Out of the box you'll see **demo mode**: 12 fictitious companies (`DEMO…` symbols), 6 fictitious funds and an illustrative macro snapshot. Every screen labels them **Synthetic demo**. Set `ARTH_DEMO_MODE=false` to hide them.

## Docker

```bash
cp .env.example .env    # fill in keys
docker compose up --build
```

PostgreSQL is initialised from `backend/app/db/schema.sql`, and the app's own tables are created on first start.

## Connecting real data

1. **Screener.in fundamentals.** Screener has no public API. With a premium account, export a company with *Export to Excel*, then upload it on **Data Sources** and set the NSE symbol. For a broad universe, export a screen as CSV and upload it. Arth never scrapes or logs in for you.
2. **AMFI NAVs.** Click *Fetch latest NAVs* on Data Sources, or schedule `python -m app.workers.refresh amfi` at about 23:30 IST on weekdays.
3. **Live and historical prices.** Set `KITE_API_KEY` and `KITE_ACCESS_TOKEN`. This needs Kite Connect's paid plan, and the access token expires daily, so automate the login flow. Prices attach automatically to uploaded companies whose symbol matches. Short-term trade setups unlock only with fresh, non-synthetic prices.
4. **Claude.** Set `ANTHROPIC_API_KEY`. The default model is `claude-sonnet-5-5`, which you can override with `CLAUDE_MODEL`.

## Adding a data provider

Subclass `SourceAdapter` (`app/data/base.py`), declare `provides` and `priority`, return canonical models with a `Source` (including freshness), and register it in `build_registry()`. Analytics and the AI pick it up with no other changes.

## Safety rules enforced in code

- Every figure carries a source id, and every source has a freshness level. The UI shows both.
- `technicals.freshness_check` blocks entry/stop/target output on synthetic, stale or >3-trading-day-old prices.
- Frameworks return **N/A** with a reason when unsuitable or under-supplied. Nikhil Kamath's lens is unscored by design.
- The agent's answers go through `grounding_check`, which flags any number that doesn't match a tool output, and a critic pass that adds counterpoints.
- Confidence measures data completeness and source reliability, never upside.

## Known limitations and next steps

- RAG over annual reports and concall transcripts is specified (`app/ai/knowledge.py`, `knowledge_chunks` table) but not implemented.
- There's no news or exchange-filings feed yet. The dashboard interprets macro data only, and labels which parts are interpretation.
- The Screener Data Sheet parser was built against the known layout and tested with a synthetic workbook. Validate it with your first real export.
- Bank-specific metrics (NIM, GNPA, CASA) aren't modelled, so several frameworks report N/A for lenders.
- Fund expense ratios, holdings and managers have to come from AMC factsheets. There's no factsheet adapter yet.
- The app is single-user with no authentication. Add auth before exposing it publicly.

## Static preview build

`NEXT_PUBLIC_PREVIEW=1 npm run build` in `frontend/` exports a read-only, single-page version that runs on a bundled snapshot of the demo API (`lib/preview-data.json`, regenerated by `scripts/dump_preview.py`). It's useful for showing the UI without running the backend.
