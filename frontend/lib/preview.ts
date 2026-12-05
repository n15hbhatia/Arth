// Static preview mode (NEXT_PUBLIC_PREVIEW=1): serves a bundled snapshot of the demo API.
// Read-only: anything that would change data returns a clear message instead.
import data from "./preview-data.json";

const D: any = data;
const OPS: Record<string, (a: any, b: any) => boolean> = {
  ">": (a, b) => a > b, ">=": (a, b) => a >= b, "<": (a, b) => a < b, "<=": (a, b) => a <= b, "==": (a, b) => a == b, "!=": (a, b) => a != b,
};
const READ_ONLY = "This is a read-only preview on a snapshot of demo data. Run Arth locally (see README) to add, save or upload.";

export async function previewApi(path: string, init?: RequestInit): Promise<any> {
  const method = (init?.method || "GET").toUpperCase();
  const body = init?.body && typeof init.body === "string" ? JSON.parse(init.body) : null;
  if (method === "GET") {
    if (path.startsWith("/companies?q=")) {
      const q = decodeURIComponent(path.slice(13)).toLowerCase();
      return D["/companies"].filter((r: any) => !q || r.symbol.toLowerCase().includes(q) || r.name.toLowerCase().includes(q) || r.sector.toLowerCase().includes(q));
    }
    if (path in D) return structuredClone(D[path]);
    throw new Error(`Not in preview snapshot: ${path}`);
  }
  if (method === "POST" && path === "/screen") {
    const f: any[] = [...(body.preset ? D.__presets[body.preset] : []), ...(body.filters || []).map((x: any) => [x.field, x.op, x.value])];
    const rows = D.__universe.filter((r: any) => f.every(([k, op, v]) => r[k] != null && OPS[op](r[k], v)));
    const s = body.sort;
    if (s) rows.sort((a: any, b: any) => (a[s] == null ? 1 : 0) - (b[s] == null ? 1 : 0) || (b[s] ?? 0) - (a[s] ?? 0));
    return { count: rows.length, universe: D.__universe.length, results: rows, note: "Companies missing a filtered metric are excluded." };
  }
  if (method === "POST" && path === "/funds/compare") return body.codes.map((c: string) => structuredClone(D[`/funds/${c}`]));
  if (method === "POST" && path === "/chat") {
    const q = body.messages[body.messages.length - 1].content;
    const hit = D.__chat[q];
    if (hit) return hit;
    return { answer: `_Preview: the chat here only replays answers to the suggested prompts. Run Arth with an \`ANTHROPIC_API_KEY\` for full conversational research._\n\nYou asked: “${q.replace(/[<>]/g, "")}”`, counterpoints: "", tool_calls: [], sources: [], ungrounded_numbers: [], mode: "offline", thread_id: "preview" };
  }
  throw new Error(READ_ONLY);
}
