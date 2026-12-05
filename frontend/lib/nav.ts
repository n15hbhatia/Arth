"use client";
// Navigation for the single-file static preview: routes live in location.hash as plain names
// ("#stock-DEMOSMALL", "#funds"), because the artifact viewer only syncs simple hashes.
import { useEffect, useState } from "react";

let pendingQuery: string | null = null;

export function hrefToHash(href: string): string {
  const [path, qs] = href.split("?");
  if (qs) pendingQuery = new URLSearchParams(qs).get("q");
  const parts = path.split("/").filter(Boolean);
  return parts.join("-");
}

export function hashToPath(hash: string): string {
  const h = hash.replace(/^#/, "");
  if (!h) return "/";
  if (h.startsWith("stock-")) return `/stock/${h.slice(6)}`;
  return `/${h}`;
}

export function go(href: string) {
  const h = hrefToHash(href);
  if (window.location.hash.replace(/^#/, "") === h) window.dispatchEvent(new HashChangeEvent("hashchange"));
  else window.location.hash = h;
  window.scrollTo(0, 0);
}

export function takePendingQuery(): string | null {
  const q = pendingQuery;
  pendingQuery = null;
  return q;
}

export function useHashPath(): string {
  const [p, setP] = useState("/");
  useEffect(() => {
    const on = () => setP(hashToPath(window.location.hash));
    on();
    window.addEventListener("hashchange", on);
    // Turn every in-app link click into a hash change before Next's router sees it.
    const click = (e: MouseEvent) => {
      const a = (e.target as HTMLElement)?.closest?.("a");
      const href = a?.getAttribute("href");
      if (!a || !href || !href.startsWith("/") || e.metaKey || e.ctrlKey) return;
      e.preventDefault();
      e.stopPropagation();
      go(href);
    };
    window.addEventListener("click", click, true);
    return () => { window.removeEventListener("hashchange", on); window.removeEventListener("click", click, true); };
  }, []);
  return p;
}
