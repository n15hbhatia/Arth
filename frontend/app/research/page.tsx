"use client";
import { Suspense, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Badge, Button, FreshBadge, PageHeader } from "../../components/ui";
import { api, PREVIEW } from "../../lib/api";
import { takePendingQuery } from "../../lib/nav";

const SUGGESTIONS = [
  "Analyse DEMOCONS using Buffett and Lynch's frameworks",
  "Find small-cap companies with improving ROCE and strong cash flows",
  "Compare DEMOPHARMA and DEMODIAG",
  "Which companies could benefit from defence indigenisation?",
  "Find undervalued companies with strong balance sheets",
  "Compare Demo Flexi Cap Fund with other flexi-cap funds",
  "Analyse my portfolio and identify concentration risks",
  "Challenge my thesis: DEMOSMALL will compound at 30% for a decade",
  "What would Buffett disagree with in a bull case for DEMOEMS?",
];

type Msg = { role: "user" | "assistant"; content: string; meta?: any };

function Chat() {
  const sp = useSearchParams();
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [thread, setThread] = useState<string | null>(null);
  const end = useRef<HTMLDivElement>(null);
  const started = useRef(false);

  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs, busy]);
  useEffect(() => {
    const q = PREVIEW ? takePendingQuery() : sp.get("q");
    if (q && !started.current) { started.current = true; send(q); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sp]);

  async function send(text: string) {
    if (!text.trim() || busy) return;
    const next: Msg[] = [...msgs, { role: "user", content: text }];
    setMsgs(next);
    setInput("");
    setBusy(true);
    try {
      const res = await api("/chat", { method: "POST", body: JSON.stringify({ thread_id: thread, messages: next.map(({ role, content }) => ({ role, content })) }) });
      setThread(res.thread_id);
      setMsgs([...next, { role: "assistant", content: res.answer, meta: res }]);
    } catch (e: any) {
      setMsgs([...next, { role: "assistant", content: `⚠ ${e.message}` }]);
    } finally { setBusy(false); }
  }

  return (
    <div className="flex h-[calc(100vh-45px)] flex-col">
      <PageHeader title="AI Research" sub="An independent analyst. It cites sources, shows data freshness, challenges your assumptions and won't invent figures."
        right={<Button kind="ghost" onClick={() => { setMsgs([]); setThread(null); }}>New thread</Button>} />
      <div className="flex-1 overflow-y-auto">
        <div className="mx-auto max-w-[920px] px-6 py-5">
          {msgs.length === 0 && (
            <div>
              <div className="label mb-2">Try</div>
              <div className="grid grid-cols-2 gap-2">
                {SUGGESTIONS.map((s) => (
                  <button key={s} onClick={() => send(s)} className="border border-line bg-panel px-3 py-2 text-left text-[12.5px] text-muted hover:border-accent hover:text-ink">{s}</button>
                ))}
              </div>
            </div>
          )}
          {msgs.map((m, i) => m.role === "user" ? (
            <div key={i} className="mb-4 mt-6 flex justify-end"><div className="max-w-[80%] border border-line2 bg-panel2 px-3 py-2">{m.content}</div></div>
          ) : (
            <div key={i} className="mb-6 border-l-2 border-accent/50 pl-4">
              <div className="prose-arth"><ReactMarkdown remarkPlugins={[remarkGfm]}>{m.content}</ReactMarkdown></div>
              {m.meta && <Meta meta={m.meta} />}
            </div>
          ))}
          {busy && <div className="pl-4 text-muted"><span className="num animate-pulse">▍</span> Researching: calling tools, checking sources…</div>}
          <div ref={end} />
        </div>
      </div>
      <form onSubmit={(e) => { e.preventDefault(); send(input); }} className="border-t border-line bg-panel px-6 py-3">
        <div className="mx-auto flex max-w-[920px] gap-2">
          <textarea value={input} onChange={(e) => setInput(e.target.value)} rows={2} placeholder="Ask about a company, fund, screen, your portfolio, or ask Arth to challenge your thesis…"
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(input); } }} className="flex-1 resize-none" />
          <Button type="submit" kind="primary" disabled={busy}>Send</Button>
        </div>
      </form>
    </div>
  );
}

function Meta({ meta }: { meta: any }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="mt-3 space-y-2">
      {meta.counterpoints && <div className="prose-arth border border-line bg-panel px-3 py-1"><ReactMarkdown remarkPlugins={[remarkGfm]}>{meta.counterpoints}</ReactMarkdown></div>}
      {meta.ungrounded_numbers?.length > 0 && (
        <div className="border border-warn/40 bg-warn/5 px-3 py-1.5 text-[12px] text-warn">
          Grounding check: these figures didn&apos;t match any tool output, so verify them before relying on them: {meta.ungrounded_numbers.join(", ")}
        </div>
      )}
      <div className="flex flex-wrap items-center gap-1.5">
        <Badge kind={meta.mode === "claude" ? "accent" : "warn"}>{meta.mode === "claude" ? meta.model : "offline mode"}</Badge>
        {meta.sources?.map((s: any) => <span key={s.id} title={`${s.label}${s.reporting_period ? " · " + s.reporting_period : ""}`} className="flex items-center gap-1 border border-line px-1.5 py-[1px] text-[11px] text-muted"><span className="num">{s.id}</span><FreshBadge f={s.freshness} /></span>)}
        {meta.tool_calls?.length > 0 && <button onClick={() => setOpen(!open)} className="text-[11px] text-accent">{open ? "Hide" : "Show"} {meta.tool_calls.length} tool call(s)</button>}
      </div>
      {open && <pre className="num overflow-x-auto border border-line bg-panel p-2 text-[11px] text-muted">{meta.tool_calls.map((t: any) => `${t.ok ? "✓" : "✗"} ${t.tool}(${JSON.stringify(t.args)})`).join("\n")}</pre>}
    </div>
  );
}

export default function ResearchPage() {
  return <Suspense><Chat /></Suspense>;
}
