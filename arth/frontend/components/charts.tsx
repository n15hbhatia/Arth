"use client";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, ComposedChart, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { n } from "../lib/format";

const axis = { stroke: "var(--faint)", fontSize: 10.5, fontFamily: "var(--font-mono)", tickLine: false, axisLine: false } as const;
const tip = {
  contentStyle: { background: "var(--panel-solid)", border: "1px solid var(--line-strong)", borderRadius: 2, fontSize: 12, fontFamily: "var(--font-mono)" },
  labelStyle: { color: "var(--muted)" },
  itemStyle: { color: "var(--text)" },
};

export function PriceChart({ data, height = 260, showDma = true }: { data: any[]; height?: number; showDma?: boolean }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <ComposedChart data={data} margin={{ top: 6, right: 8, left: 0, bottom: 0 }}>
        <CartesianGrid stroke="var(--line)" vertical={false} />
        <XAxis dataKey="d" {...axis} minTickGap={50} tickFormatter={(d) => d?.slice(2, 7)} />
        <YAxis {...axis} domain={["auto", "auto"]} width={56} tickFormatter={(v) => n(v, 0)} orientation="right" />
        <Tooltip {...tip} formatter={(v: any) => n(v, 2)} />
        <Line type="linear" dataKey="c" name="Close" stroke="var(--chart-1)" dot={false} strokeWidth={1.4} isAnimationActive={false} />
        {showDma && <Line type="linear" dataKey="sma50" name="50 DMA" stroke="var(--chart-2)" dot={false} strokeWidth={1} isAnimationActive={false} />}
        {showDma && <Line type="linear" dataKey="sma200" name="200 DMA" stroke="var(--chart-3)" dot={false} strokeWidth={1} strokeDasharray="3 3" isAnimationActive={false} />}
        {showDma && <Legend iconType="plainline" wrapperStyle={{ fontSize: 11 }} />}
      </ComposedChart>
    </ResponsiveContainer>
  );
}

export function AreaSpark({ data, k = "c", height = 140 }: { data: any[]; k?: string; height?: number }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
        <XAxis dataKey="d" hide />
        <YAxis hide domain={["auto", "auto"]} />
        <Tooltip {...tip} formatter={(v: any) => n(v, 2)} />
        <Area type="linear" dataKey={k} stroke="var(--chart-1)" fill="var(--chart-1)" fillOpacity={0.08} strokeWidth={1.3} isAnimationActive={false} />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function Bars({ data, bars, height = 220 }: { data: any[]; bars: { key: string; name: string; color?: string }[]; height?: number }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 6, right: 8, left: 0, bottom: 0 }} barGap={1}>
        <CartesianGrid stroke="var(--line)" vertical={false} />
        <XAxis dataKey="x" {...axis} />
        <YAxis {...axis} width={56} tickFormatter={(v) => n(v, 0)} />
        <Tooltip {...tip} formatter={(v: any) => n(v, 1)} cursor={{ fill: "var(--panel-2)" }} />
        <Legend wrapperStyle={{ fontSize: 11 }} iconType="square" />
        {bars.map((b, i) => <Bar key={b.key} dataKey={b.key} name={b.name} fill={b.color || `var(--chart-${i + 1})`} isAnimationActive={false} />)}
      </BarChart>
    </ResponsiveContainer>
  );
}

export function Lines({ data, lines, height = 220, unit = "" }: { data: any[]; lines: { key: string; name: string }[]; height?: number; unit?: string }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 6, right: 8, left: 0, bottom: 0 }}>
        <CartesianGrid stroke="var(--line)" vertical={false} />
        <XAxis dataKey="x" {...axis} minTickGap={30} />
        <YAxis {...axis} width={48} tickFormatter={(v) => `${n(v, 0)}${unit}`} domain={["auto", "auto"]} />
        <Tooltip {...tip} formatter={(v: any) => `${n(v, 1)}${unit}`} />
        <Legend wrapperStyle={{ fontSize: 11 }} iconType="plainline" />
        {lines.map((l, i) => <Line key={l.key} dataKey={l.key} name={l.name} stroke={`var(--chart-${i + 1})`} dot={{ r: 1.5 }} strokeWidth={1.4} isAnimationActive={false} connectNulls />)}
      </LineChart>
    </ResponsiveContainer>
  );
}

export function HBar({ items, max }: { items: { label: string; value: number }[]; max?: number }) {
  const m = max ?? Math.max(...items.map((i) => Math.abs(i.value)), 1);
  return (
    <div className="space-y-1.5">
      {items.map((i) => (
        <div key={i.label} className="grid grid-cols-[130px_1fr_56px] items-center gap-2 text-[12px]">
          <span className="truncate text-muted">{i.label}</span>
          <div className="h-[6px] bg-panel2"><div className={`h-full ${i.value >= 0 ? "bg-accent" : "bg-neg"}`} style={{ width: `${(Math.abs(i.value) / m) * 100}%` }} /></div>
          <span className="num text-right">{n(i.value, 1)}</span>
        </div>
      ))}
    </div>
  );
}
