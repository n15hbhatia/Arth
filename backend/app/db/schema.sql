-- Arth production schema (PostgreSQL 15+).
-- User-state tables (notes, watchlist, holdings, ai_messages, audit_log) are also created
-- automatically by SQLAlchemy in app/db/store.py. The market-data tables below are populated by
-- the ingestion workers as adapters are connected.

CREATE TABLE IF NOT EXISTS sources (
  id               TEXT PRIMARY KEY,
  adapter          TEXT NOT NULL,              -- screener_export | amfi | kite | rbi | filing | demo
  label            TEXT NOT NULL,
  url_or_file      TEXT,
  retrieved_at     TIMESTAMPTZ NOT NULL,
  reporting_period TEXT,
  freshness        TEXT NOT NULL CHECK (freshness IN ('realtime','delayed','eod','periodic','stale','synthetic')),
  checksum         TEXT,
  note             TEXT
);

CREATE TABLE IF NOT EXISTS companies (
  symbol      TEXT PRIMARY KEY,
  name        TEXT NOT NULL,
  exchange    TEXT NOT NULL DEFAULT 'NSE',
  isin        TEXT UNIQUE,
  bse_code    TEXT,
  sector      TEXT,
  industry    TEXT,
  is_financial BOOLEAN NOT NULL DEFAULT FALSE,
  description TEXT,
  updated_at  TIMESTAMPTZ DEFAULT now()
);

-- Long/narrow so new line items need no migration. Values in ₹ crore.
CREATE TABLE IF NOT EXISTS financial_periods (
  symbol      TEXT REFERENCES companies(symbol) ON DELETE CASCADE,
  period_end  DATE NOT NULL,
  period_type TEXT NOT NULL CHECK (period_type IN ('annual','quarterly')),
  statement   TEXT NOT NULL CHECK (statement IN ('pl','bs','cf')),
  line_item   TEXT NOT NULL,
  value       NUMERIC,
  consolidated BOOLEAN NOT NULL DEFAULT TRUE,
  source_id   TEXT REFERENCES sources(id),
  ingested_at TIMESTAMPTZ DEFAULT now(),
  PRIMARY KEY (symbol, period_end, period_type, statement, line_item, consolidated)
);

CREATE TABLE IF NOT EXISTS prices (
  symbol    TEXT REFERENCES companies(symbol) ON DELETE CASCADE,
  d         DATE NOT NULL,
  open NUMERIC, high NUMERIC, low NUMERIC, close NUMERIC NOT NULL, volume BIGINT,
  source_id TEXT REFERENCES sources(id),
  PRIMARY KEY (symbol, d)
);

CREATE TABLE IF NOT EXISTS shareholding (
  symbol     TEXT REFERENCES companies(symbol) ON DELETE CASCADE,
  period_end DATE NOT NULL,
  promoter NUMERIC, fii NUMERIC, dii NUMERIC, public NUMERIC, pledged_pct NUMERIC,
  source_id  TEXT REFERENCES sources(id),
  PRIMARY KEY (symbol, period_end)
);

CREATE TABLE IF NOT EXISTS mutual_funds (
  scheme_code   TEXT PRIMARY KEY,
  name          TEXT NOT NULL,
  amc           TEXT,
  category      TEXT,
  plan          TEXT CHECK (plan IN ('direct','regular')),
  option        TEXT CHECK (option IN ('growth','idcw')),
  benchmark     TEXT,
  expense_ratio NUMERIC,
  aum_cr        NUMERIC,
  manager       TEXT,
  manager_since INT,
  turnover      NUMERIC,
  is_index      BOOLEAN DEFAULT FALSE,
  factsheet_source_id TEXT REFERENCES sources(id)
);

CREATE TABLE IF NOT EXISTS fund_nav (
  scheme_code TEXT REFERENCES mutual_funds(scheme_code) ON DELETE CASCADE,
  nav_date    DATE NOT NULL,
  nav         NUMERIC NOT NULL,
  source_id   TEXT REFERENCES sources(id),
  PRIMARY KEY (scheme_code, nav_date)
);

CREATE TABLE IF NOT EXISTS fund_holdings (
  scheme_code TEXT REFERENCES mutual_funds(scheme_code) ON DELETE CASCADE,
  as_of       DATE NOT NULL,
  symbol      TEXT,
  isin        TEXT,
  weight      NUMERIC NOT NULL,
  source_id   TEXT REFERENCES sources(id),
  PRIMARY KEY (scheme_code, as_of, isin)
);

CREATE TABLE IF NOT EXISTS macro_series (
  series     TEXT NOT NULL,          -- repo_rate | cpi_yoy | gdp_yoy | usd_inr | brent | fii_flow | dii_flow
  d          DATE NOT NULL,
  value      NUMERIC NOT NULL,
  source_id  TEXT REFERENCES sources(id),
  PRIMARY KEY (series, d)
);

CREATE TABLE IF NOT EXISTS research_reports (
  id          BIGSERIAL PRIMARY KEY,
  symbol      TEXT,
  created_at  TIMESTAMPTZ DEFAULT now(),
  report      JSONB NOT NULL,
  confidence  TEXT,
  source_ids  TEXT[]
);

CREATE TABLE IF NOT EXISTS knowledge_chunks (       -- RAG over annual reports / concalls
  id          BIGSERIAL PRIMARY KEY,
  symbol      TEXT,
  doc_title   TEXT,
  page        INT,
  content     TEXT NOT NULL,
  embedding   BYTEA,                                -- or vector(1024) with pgvector
  source_id   TEXT REFERENCES sources(id)
);

CREATE INDEX IF NOT EXISTS idx_fin_symbol ON financial_periods(symbol, period_type, period_end);
CREATE INDEX IF NOT EXISTS idx_prices_symbol ON prices(symbol, d DESC);
CREATE INDEX IF NOT EXISTS idx_nav_scheme ON fund_nav(scheme_code, nav_date DESC);
