"""RAG knowledge base over annual reports, concall transcripts and filings (interface — next phase).

Planned pipeline:
  1. Ingest PDF (company IR page / exchange filing) → extract text per page (pypdf / pdfplumber).
  2. Chunk ~800 tokens with 100 overlap, keep (symbol, doc_title, page, source_id).
  3. Embed (Voyage AI or any embedding provider) → store in knowledge_chunks (pgvector).
  4. Expose a `search_filings(symbol, query)` tool to the agent; every chunk returned carries its page reference
     so answers can cite "Annual Report FY2026, p.43".
"""
from __future__ import annotations

from typing import Protocol


class KnowledgeBase(Protocol):
    def ingest_pdf(self, symbol: str, title: str, content: bytes, source_id: str) -> int: ...
    def search(self, symbol: str | None, query: str, k: int = 6) -> list[dict]: ...
