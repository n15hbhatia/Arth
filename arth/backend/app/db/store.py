"""Persistence for user state (library, watchlist, holdings, chat). SQLite in dev, PostgreSQL in prod."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import (JSON, Column, DateTime, Float, Integer, MetaData, String, Table, Text, create_engine, delete,
                        insert, select, update)

from app.config import settings

md = MetaData()

notes = Table("notes", md,
              Column("id", Integer, primary_key=True, autoincrement=True),
              Column("kind", String(20), nullable=False, default="note"),   # note | thesis | report
              Column("symbol", String(40)), Column("title", String(200)), Column("body", Text),
              Column("payload", JSON), Column("created_at", DateTime(timezone=True)))

watchlist = Table("watchlist", md,
                  Column("symbol", String(40), primary_key=True),
                  Column("added_at", DateTime(timezone=True)),
                  Column("baseline", JSON),            # metrics snapshot at add time, for change alerts
                  Column("alert_rules", JSON))

holdings = Table("holdings", md,
                 Column("id", Integer, primary_key=True, autoincrement=True),
                 Column("kind", String(10), nullable=False), Column("identifier", String(40), nullable=False),
                 Column("qty", Float, nullable=False), Column("avg_cost", Float, nullable=False))

chat = Table("ai_messages", md,
             Column("id", Integer, primary_key=True, autoincrement=True),
             Column("thread_id", String(64), index=True), Column("role", String(16)), Column("content", Text),
             Column("meta", JSON), Column("created_at", DateTime(timezone=True)))

audit = Table("audit_log", md,
              Column("id", Integer, primary_key=True, autoincrement=True),
              Column("event", String(40)), Column("detail", JSON), Column("created_at", DateTime(timezone=True)))


class Store:
    def __init__(self, url: str):
        kw = {"connect_args": {"check_same_thread": False}} if url.startswith("sqlite") else {"pool_pre_ping": True}
        self.engine = create_engine(url, future=True, **kw)
        md.create_all(self.engine)

    def _now(self):
        return datetime.now(timezone.utc)

    # --- library ---
    def add_note(self, kind: str, symbol: Optional[str], title: str, body: str, payload: Any = None) -> int:
        with self.engine.begin() as c:
            r = c.execute(insert(notes).values(kind=kind, symbol=symbol, title=title, body=body, payload=payload,
                                               created_at=self._now()))
            return r.inserted_primary_key[0]

    def list_notes(self, symbol: Optional[str] = None, kind: Optional[str] = None) -> list[dict]:
        q = select(notes).order_by(notes.c.created_at.desc())
        if symbol:
            q = q.where(notes.c.symbol == symbol)
        if kind:
            q = q.where(notes.c.kind == kind)
        with self.engine.connect() as c:
            return [dict(r._mapping) for r in c.execute(q)]

    def delete_note(self, nid: int):
        with self.engine.begin() as c:
            c.execute(delete(notes).where(notes.c.id == nid))

    # --- watchlist ---
    def watch(self, symbol: str, baseline: dict, rules: Optional[dict] = None):
        with self.engine.begin() as c:
            c.execute(delete(watchlist).where(watchlist.c.symbol == symbol))
            c.execute(insert(watchlist).values(symbol=symbol, added_at=self._now(), baseline=baseline, alert_rules=rules or {}))

    def unwatch(self, symbol: str):
        with self.engine.begin() as c:
            c.execute(delete(watchlist).where(watchlist.c.symbol == symbol))

    def watchlist(self) -> list[dict]:
        with self.engine.connect() as c:
            return [dict(r._mapping) for r in c.execute(select(watchlist).order_by(watchlist.c.added_at))]

    # --- holdings ---
    def add_holding(self, kind: str, identifier: str, qty: float, avg_cost: float) -> int:
        with self.engine.begin() as c:
            return c.execute(insert(holdings).values(kind=kind, identifier=identifier, qty=qty, avg_cost=avg_cost)).inserted_primary_key[0]

    def update_holding(self, hid: int, qty: float, avg_cost: float):
        with self.engine.begin() as c:
            c.execute(update(holdings).where(holdings.c.id == hid).values(qty=qty, avg_cost=avg_cost))

    def delete_holding(self, hid: int):
        with self.engine.begin() as c:
            c.execute(delete(holdings).where(holdings.c.id == hid))

    def holdings(self) -> list[dict]:
        with self.engine.connect() as c:
            return [dict(r._mapping) for r in c.execute(select(holdings).order_by(holdings.c.id))]

    # --- chat & audit ---
    def log_message(self, thread_id: str, role: str, content: str, meta: Any = None):
        with self.engine.begin() as c:
            c.execute(insert(chat).values(thread_id=thread_id, role=role, content=content, meta=meta, created_at=self._now()))

    def thread(self, thread_id: str) -> list[dict]:
        with self.engine.connect() as c:
            return [dict(r._mapping) for r in c.execute(select(chat).where(chat.c.thread_id == thread_id).order_by(chat.c.id))]

    def audit(self, event: str, detail: Any):
        with self.engine.begin() as c:
            c.execute(insert(audit).values(event=event, detail=json.loads(json.dumps(detail, default=str)), created_at=self._now()))


_store: Optional[Store] = None


def get_store() -> Store:
    global _store
    if _store is None:
        _store = Store(settings.database_url)
    return _store
