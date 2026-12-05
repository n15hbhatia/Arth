"""Claude research agent: tool-use loop → draft → critic pass → numeric grounding check."""
from __future__ import annotations

import re
from typing import Any, Optional

from app.ai.prompts import CRITIC_PROMPT, SYSTEM_PROMPT
from app.ai.tools import TOOL_SPECS, ToolBox, to_json
from app.config import settings
from app.data.registry import DataRegistry
from app.db.store import Store

MAX_STEPS = 8
NUM_RE = re.compile(r"(?<![\w.])[-−]?₹?\s?(\d{1,3}(?:,\d{2,3})+|\d+(?:\.\d+)?)\s?(%|×|x\b|cr\b)?")


def _numbers_in(text: str) -> list[float]:
    out = []
    for m in NUM_RE.finditer(text):
        try:
            out.append(float(m.group(1).replace(",", "")))
        except ValueError:
            pass
    return out


def grounding_check(answer: str, tool_payloads: list[str]) -> list[str]:
    """Flags numbers in the answer that don't match (within rounding) any number returned by tools.

    Ignores small integers (counts, list numbering), years, and the framework scale constants.
    A heuristic guard, not proof — it catches invented figures like a P/E that no tool returned.
    """
    pool: list[float] = []
    for p in tool_payloads:
        pool.extend(_numbers_in(p))
    pool_set = pool
    flagged = []
    for m in NUM_RE.finditer(answer):
        raw = m.group(1)
        try:
            v = float(raw.replace(",", ""))
        except ValueError:
            continue
        if (v.is_integer() and v <= 12) or (1900 <= v <= 2100 and v.is_integer()) or v in (10.0, 22.5, 100.0):
            continue
        ok = any(abs(v - x) <= max(0.051 if "." in raw else 0.51, abs(x) * 0.006) or
                 abs(v - x * 100) <= 0.6 or abs(v * 100 - x) <= 0.6 for x in pool_set)
        if not ok:
            flagged.append(m.group(0).strip())
    return sorted(set(flagged))


class ResearchAgent:
    def __init__(self, reg: DataRegistry, store: Store, client: Any = None):
        self.reg, self.store = reg, store
        self.client = client
        if self.client is None and settings.anthropic_api_key:
            import anthropic
            self.client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    @property
    def online(self) -> bool:
        return self.client is not None

    def chat(self, messages: list[dict], critic: bool = True) -> dict:
        tb = ToolBox(self.reg, self.store)
        if not self.online:
            return offline_answer(messages[-1]["content"], tb)
        convo = [{"role": m["role"], "content": m["content"]} for m in messages]
        payloads: list[str] = []
        final_text = ""
        for _ in range(MAX_STEPS):
            resp = self.client.messages.create(model=settings.claude_model, max_tokens=4000, system=SYSTEM_PROMPT,
                                               tools=TOOL_SPECS, messages=convo)
            texts = [b.text for b in resp.content if b.type == "text"]
            uses = [b for b in resp.content if b.type == "tool_use"]
            if not uses:
                final_text = "\n".join(texts)
                break
            convo.append({"role": "assistant", "content": [b.model_dump() for b in resp.content]})
            results = []
            for u in uses:
                out = tb.run(u.name, u.input or {})
                js = to_json(out)
                payloads.append(js)
                results.append({"type": "tool_result", "tool_use_id": u.id, "content": js})
            convo.append({"role": "user", "content": results})
        else:
            final_text = "I hit the research step limit before finishing. Try narrowing the question."

        counter = ""
        if critic and payloads and len(final_text) > 400:
            try:
                cr = self.client.messages.create(
                    model=settings.claude_model, max_tokens=900, system=CRITIC_PROMPT,
                    messages=[{"role": "user", "content": f"DRAFT:\n{final_text}\n\nTOOL DATA:\n{to_json(payloads, 40000)}"}])
                counter = "\n".join(b.text for b in cr.content if b.type == "text")
            except Exception as e:
                counter = f"_(Counterpoint pass failed: {type(e).__name__})_"
        ungrounded = grounding_check(final_text, payloads) if payloads else []
        sources = _collect_sources(payloads)
        return {"answer": final_text, "counterpoints": counter, "tool_calls": tb.calls, "sources": sources,
                "ungrounded_numbers": ungrounded, "mode": "claude", "model": settings.claude_model}


def _collect_sources(payloads: list[str]) -> list[dict]:
    import json
    seen: dict[str, dict] = {}
    for p in payloads:
        try:
            d = json.loads(p)
        except Exception:
            continue
        stack = [d]
        while stack:
            x = stack.pop()
            if isinstance(x, dict):
                if {"id", "adapter", "freshness", "label"} <= set(x):
                    seen[x["id"]] = x
                stack.extend(x.values())
            elif isinstance(x, list):
                stack.extend(x)
    return list(seen.values())


def offline_answer(question: str, tb: ToolBox) -> dict:
    """Deterministic fallback when ANTHROPIC_API_KEY is not set: routes to tools and formats results without an LLM."""
    q = question.lower()
    syms = [s for s in tb.reg.list_symbols() if s["symbol"].lower() in q or s["name"].lower().split(" ltd")[0] in q]
    lines = ["_Offline mode: no `ANTHROPIC_API_KEY` is set, so this answer is assembled from Arth's analytics without an LLM._\n"]
    sources: list[dict] = []
    if len(syms) >= 2 and ("compare" in q or " vs" in q):
        res = tb.run("compare_companies", {"symbols": [s["symbol"] for s in syms[:4]]})
        d = res["data"]
        lines.append("| Metric | " + " | ".join(d["symbols"]) + " |")
        lines.append("|---|" + "---|" * len(d["symbols"]))
        for row in d["rows"]:
            lines.append(f"| {row['metric']} | " + " | ".join("—" if row["values"][s] is None else f"{row['values'][s]:,.2f}" for s in d["symbols"]) + " |")
        sources = res.get("sources", [])
    elif syms:
        res = tb.run("get_company_report", {"symbol": syms[0]["symbol"]})
        r = res["data"]
        m = r["metrics"]
        if r["synthetic"]:
            lines.append("**⚠ Fictitious demo company. Figures are synthetic.**\n")
        lines.append(f"## {r['name']} ({r['symbol']})\n**{r['category']}**: {r['category_reason']}\n")
        lines.append(f"Data confidence: **{r['confidence']['level']}** (completeness and source reliability, not upside).\n")
        def f(k, suf=""):
            v = m.get(k)
            return "n/a" if v is None else f"{v:,.2f}{suf}"
        lines.append(f"- P/E {f('pe')} ({m.get('earnings_basis')}), PEG {f('peg')}, ROCE 5y avg {f('roce_avg_5','%')}, D/E {f('de')}")
        lines.append(f"- Sales CAGR 5y {f('rev_cagr_5','%')}, profit CAGR 5y {f('profit_cagr_5','%')}, cash conversion {f('cash_conversion_5')}")
        v = r["valuation"]
        if v.get("intrinsic_base"):
            lines.append(f"- Intrinsic range ₹{v['intrinsic_low']:,.0f}–₹{v['intrinsic_high']:,.0f} (central ₹{v['intrinsic_base']:,.0f}); margin of safety {v.get('margin_of_safety_pct')}%")
        lines.append("\n**Framework scores**")
        for fw in r["frameworks"]:
            lines.append(f"- {fw['investor']}: {fw['score'] if fw['score'] is not None else 'N/A'}")
        if r["red_flags"]:
            lines.append("\n**Red flags**")
            lines += [f"- [{x['severity']}] {x['title']}: {x['evidence']}" for x in r["red_flags"]]
        lines.append("\n**What would invalidate the thesis**")
        lines += [f"- {x}" for x in r["thesis"]["invalidate"]]
        sources = r["sources"]
    elif any(k in q for k in ("screen", "find", "small-cap", "small cap", "undervalued", "compound")):
        preset = ("improving_roce_cash" if "roce" in q else "undervalued_strong_bs" if "undervalued" in q
                  else "compounders" if "compound" in q else "emerging_growth")
        res = tb.run("run_screen", {"preset": preset})
        lines.append(f"Preset screen **{preset}**: {res['data']['count']} match(es) out of {res['data']['universe']}.")
        for r in res["data"]["results"]:
            lines.append(f"- {r['name']} ({r['symbol']}): ROCE 5y {r.get('roce_avg_5')}, PEG {r.get('peg')}, red flags {r.get('red_flags')}")
    elif "portfolio" in q:
        res = tb.run("analyze_my_portfolio", {})
        if res.get("data"):
            d = res["data"]
            lines.append(f"Portfolio value ₹{d['total_value']:,.0f}. Effective positions: {d['concentration']['effective_positions']}.")
            lines += [f"- ⚠ {x}" for x in d["flags"]] + [f"- → {x}" for x in d["suggestions"]]
        else:
            lines.append(res.get("error", "No holdings."))
    else:
        lines.append("Name a company (e.g. DEMOCONS), ask to *compare* two, *find/screen* for ideas, or *analyse my portfolio*. "
                     "Set ANTHROPIC_API_KEY for full conversational research.")
    lines.append("\n_Research, not personalised advice._")
    return {"answer": "\n".join(lines), "counterpoints": "", "tool_calls": tb.calls, "sources": sources,
            "ungrounded_numbers": [], "mode": "offline"}
