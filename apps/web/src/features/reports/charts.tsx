"use client";

/**
 * Dashboard charts. Colors come from the --chart-N tokens (fixed categorical order,
 * validated palette, separate light/dark steps). Text always uses text tokens; every
 * chart has a legend for ≥ 2 series and a hover tooltip.
 */
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { CostBreakdown, CountRow, DayCounts, ProgressPoint } from "@/features/reports/api";
import { formatMoney } from "@/lib/format";
import { cn } from "@/lib/utils";

const C1 = "var(--chart-1)";
const C2 = "var(--chart-2)";
const C3 = "var(--chart-3)";
const AXIS = { fontSize: 11, fill: "var(--muted-foreground)" };

function shortDay(iso: string) {
  const [y, m, d] = iso.split("-").map(Number);
  return new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "UTC" }).format(
    new Date(Date.UTC(y, m - 1, d)),
  );
}

export function Legend({ items }: { items: { label: string; color: string; dashed?: boolean }[] }) {
  return (
    <div className="text-muted-foreground flex flex-wrap gap-x-4 gap-y-1 text-xs">
      {items.map((i) => (
        <span key={i.label} className="inline-flex items-center gap-1.5">
          {i.dashed ? (
            <span className="inline-block w-4 border-t-2 border-dashed" style={{ borderColor: i.color }} />
          ) : (
            <span className="inline-block size-2 rounded-sm" style={{ background: i.color }} />
          )}
          {i.label}
        </span>
      ))}
    </div>
  );
}

type TipRow = { name: string; value: string; color: string };

function TooltipBox({ title, rows }: { title: string; rows: TipRow[] }) {
  return (
    <div className="bg-popover text-popover-foreground rounded-md border px-2.5 py-1.5 text-xs shadow-md">
      <p className="mb-1 font-medium">{title}</p>
      {rows.map((r) => (
        <p key={r.name} className="flex items-center gap-2">
          <span className="inline-block size-2 rounded-sm" style={{ background: r.color }} />
          <span className="text-muted-foreground">{r.name}</span>
          <span className="ml-auto pl-3 tabular-nums">{r.value}</span>
        </p>
      ))}
    </div>
  );
}

/* eslint-disable @typescript-eslint/no-explicit-any -- recharts tooltip payload typing */
function makeTip(fmt: (v: number) => string) {
  return function Tip({ active, payload, label }: any) {
    if (!active || !payload?.length) return null;
    return (
      <TooltipBox
        title={shortDay(String(label))}
        rows={payload.map((p: any) => ({ name: p.name, value: fmt(Number(p.value)), color: p.color ?? p.stroke }))}
      />
    );
  };
}
/* eslint-enable @typescript-eslint/no-explicit-any */

/** Workers on site per day: present + half day stacked (part-to-whole of headcount). */
export function AttendanceTrend({ data, height = 180 }: { data: DayCounts[]; height?: number }) {
  if (!data.length) return <p className="text-muted-foreground text-sm">No attendance yet.</p>;
  return (
    <div className="grid gap-2">
      <Legend
        items={[
          { label: "Present", color: C1 },
          { label: "Half day", color: C2 },
        ]}
      />
      <div style={{ height }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 4, right: 4, bottom: 0, left: -20 }} barCategoryGap="25%">
            <CartesianGrid vertical={false} stroke="var(--border)" />
            <XAxis dataKey="day" tickFormatter={shortDay} tick={AXIS} tickLine={false} axisLine={false} minTickGap={16} />
            <YAxis allowDecimals={false} tick={AXIS} tickLine={false} axisLine={false} />
            <Tooltip cursor={{ fill: "var(--muted)", opacity: 0.6 }} content={makeTip((v) => String(v))} />
            <Bar dataKey="present" name="Present" stackId="a" fill={C1} stroke="var(--card)" strokeWidth={1} />
            <Bar
              dataKey="half_day"
              name="Half day"
              stackId="a"
              fill={C2}
              stroke="var(--card)"
              strokeWidth={1}
              radius={[4, 4, 0, 0]}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

/** Actual progress vs the straight-line plan over time (PRG-02). */
export function ProgressTrend({ data, height = 180 }: { data: ProgressPoint[]; height?: number }) {
  if (data.length < 2) return <p className="text-muted-foreground text-sm">Not enough history yet.</p>;
  const rows = data.map((d) => ({ day: d.day, actual: Number(d.progress_pct), planned: Number(d.planned_pct) }));
  return (
    <div className="grid gap-2">
      <Legend
        items={[
          { label: "Actual", color: C1 },
          { label: "Planned (linear)", color: "var(--muted-foreground)", dashed: true },
        ]}
      />
      <div style={{ height }}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={rows} margin={{ top: 4, right: 8, bottom: 0, left: -20 }}>
            <CartesianGrid vertical={false} stroke="var(--border)" />
            <XAxis dataKey="day" tickFormatter={shortDay} tick={AXIS} tickLine={false} axisLine={false} minTickGap={24} />
            <YAxis domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} unit="%" tick={AXIS} tickLine={false} axisLine={false} />
            <Tooltip cursor={{ stroke: "var(--muted-foreground)", strokeDasharray: "3 3" }} content={makeTip((v) => `${v.toFixed(1)}%`)} />
            <Line
              dataKey="planned"
              name="Planned"
              stroke="var(--muted-foreground)"
              strokeDasharray="4 4"
              strokeWidth={1.5}
              dot={false}
              activeDot={false}
            />
            <Line
              dataKey="actual"
              name="Actual"
              stroke={C1}
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4, stroke: "var(--card)", strokeWidth: 2 }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

const COST_PARTS = [
  { key: "labour", label: "Labour", color: C1 },
  { key: "contractors", label: "Contractors", color: C2 },
  { key: "materials", label: "Materials", color: C3 },
] as const;

/** Spend split vs budget, one row per project; the tick marks the budget. */
export function CostVsBudget({ rows }: { rows: { id: string; label: string; cost: CostBreakdown }[] }) {
  if (!rows.length) return <p className="text-muted-foreground text-sm">No projects yet.</p>;
  return (
    <div className="grid gap-3">
      <Legend items={[...COST_PARTS.map((p) => ({ label: p.label, color: p.color })), { label: "Budget", color: "var(--foreground)" }]} />
      {rows.map(({ id, label, cost }) => {
        const budget = Number(cost.budget);
        const total = Number(cost.total);
        const scale = Math.max(budget, total, 1);
        const pct = cost.pct_of_budget != null ? Number(cost.pct_of_budget) : null;
        return (
          <div key={id} className="grid gap-1">
            <div className="flex items-baseline justify-between gap-2 text-sm">
              <span className="truncate font-medium">{label}</span>
              <span className="text-muted-foreground shrink-0 text-xs tabular-nums">
                {formatMoney(total)} of {formatMoney(budget)}
                {pct != null ? (
                  <span className={cn("ml-1 font-medium", pct > 100 ? "text-destructive" : "text-foreground")}>
                    · {pct.toFixed(0)}%
                  </span>
                ) : null}
              </span>
            </div>
            <div className="bg-muted relative flex h-3 gap-0.5 rounded-sm">
              {COST_PARTS.map((p) => {
                const v = Number(cost[p.key]);
                if (!v) return null;
                return (
                  <div
                    key={p.key}
                    title={`${p.label}: ${formatMoney(v)}`}
                    className="h-full first:rounded-l-sm last:rounded-r-sm"
                    style={{ width: `${(v / scale) * 100}%`, background: p.color }}
                  />
                );
              })}
              {budget > 0 ? (
                <div
                  aria-hidden
                  className="bg-foreground absolute -top-0.5 h-4 w-0.5 rounded"
                  style={{ left: `calc(${(budget / scale) * 100}% - 1px)` }}
                />
              ) : null}
            </div>
          </div>
        );
      })}
    </div>
  );
}

/** Single-series horizontal bars (counts by category, sorted). */
export function CountBars({ rows, empty }: { rows: CountRow[]; empty: string }) {
  if (!rows.length) return <p className="text-muted-foreground text-sm">{empty}</p>;
  const max = Math.max(...rows.map((r) => r.count), 1);
  return (
    <div className="grid gap-2">
      {rows.map((r) => (
        <div key={r.key} className="grid grid-cols-[7rem_1fr_2rem] items-center gap-2 text-sm" title={`${r.label}: ${r.count}`}>
          <span className="text-muted-foreground truncate">{r.label}</span>
          <div className="h-2.5">
            <div className="h-full rounded-r" style={{ width: `${(r.count / max) * 100}%`, background: C1 }} />
          </div>
          <span className="text-right tabular-nums">{r.count}</span>
        </div>
      ))}
    </div>
  );
}
