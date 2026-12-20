import { useState } from "react";

import type { PeriodAmount } from "@/types/api";
import { formatINR } from "@/utils/format";

// Validated default categorical slots 1 and 2 (dataviz reference palette, light mode).
const INFLOW = "#257de0";
const OUTFLOW = "#f47230";
const HEIGHT = 140;

function monthLabel(period: string): string {
  const [y, m] = period.split("-").map(Number);
  return new Date(y, m - 1, 1).toLocaleDateString("en-IN", { month: "short" });
}

/** Grouped bars of verified money in / out per period, with hover tooltip and a table view. */
export function MonthlyFlowChart({ data, title }: { data: PeriodAmount[]; title: string }) {
  const [hover, setHover] = useState<number | null>(null);
  const max = Math.max(1, ...data.flatMap((d) => [Number(d.inflow), Number(d.outflow)]));
  const isMonthly = data.every((d) => /^\d{4}-\d{2}$/.test(d.period));
  const label = (p: string) => (isMonthly ? monthLabel(p) : p);
  const active = hover !== null ? data[hover] : null;

  return (
    <figure className="space-y-2">
      <figcaption className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
        <span className="font-medium text-slate-800">{title}</span>
        <span className="flex gap-3" aria-hidden="true">
          <span className="flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-sm" style={{ background: INFLOW }} /> Money in
          </span>
          <span className="flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-sm" style={{ background: OUTFLOW }} /> Money out
          </span>
        </span>
      </figcaption>

      <div className="relative" onMouseLeave={() => setHover(null)}>
        {active && (
          <div className="pointer-events-none absolute -top-1 left-1/2 z-10 -translate-x-1/2 -translate-y-full rounded-md border border-slate-200 bg-white px-2.5 py-1.5 text-xs shadow-sm">
            <p className="font-medium text-slate-900">{isMonthly ? active.period : active.period}</p>
            <p className="text-slate-700">In: {formatINR(active.inflow)}</p>
            <p className="text-slate-700">Out: {formatINR(active.outflow)}</p>
          </div>
        )}
        <div
          className="flex items-end gap-1 border-b border-slate-200"
          style={{ height: HEIGHT }}
          role="img"
          aria-label={`${title}. Use the table below for exact values.`}
        >
          {data.map((d, i) => (
            <div
              key={d.period}
              className={`flex h-full flex-1 items-end justify-center gap-[2px] rounded-sm px-[1px] ${hover === i ? "bg-slate-100" : ""}`}
              onMouseEnter={() => setHover(i)}
              onFocus={() => setHover(i)}
              tabIndex={0}
              aria-label={`${d.period}: in ${formatINR(d.inflow)}, out ${formatINR(d.outflow)}`}
            >
              {[Number(d.inflow), Number(d.outflow)].map((value, j) => (
                <div
                  key={j}
                  className="w-full max-w-3 rounded-t"
                  style={{
                    height: value > 0 ? Math.max(2, (value / max) * (HEIGHT - 8)) : 0,
                    background: j === 0 ? INFLOW : OUTFLOW,
                  }}
                />
              ))}
            </div>
          ))}
        </div>
        <div className="mt-1 flex gap-1">
          {data.map((d, i) => (
            <span key={d.period} className="flex-1 truncate text-center text-[10px] text-slate-500">
              {data.length > 8 && i % 2 === 1 ? "" : label(d.period)}
            </span>
          ))}
        </div>
      </div>

      <details className="text-xs text-slate-600">
        <summary className="cursor-pointer select-none">Show as table</summary>
        <table className="mt-2 w-full text-left">
          <thead>
            <tr className="text-slate-500">
              <th className="py-1">Period</th>
              <th className="py-1 text-right">Money in</th>
              <th className="py-1 text-right">Money out</th>
            </tr>
          </thead>
          <tbody>
            {data.map((d) => (
              <tr key={d.period} className="border-t border-slate-100">
                <td className="py-1">{d.period}</td>
                <td className="py-1 text-right tabular-nums">{formatINR(d.inflow)}</td>
                <td className="py-1 text-right tabular-nums">{formatINR(d.outflow)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}
