"use client";

import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatClock } from "@/lib/api";
import { SERIES } from "@/lib/traffic";

const AXIS = { stroke: "#a3a3a3", fontSize: 11, tickLine: false, axisLine: false } as const;

export interface LivePoint {
  t: number;
  wait: number;
  waiting: number;
}

function TooltipBox({ active, payload, label, unit }: {
  active?: boolean;
  payload?: { name: string; value: number; color: string }[];
  label?: number;
  unit: string;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-md border bg-background px-2.5 py-1.5 text-xs shadow-sm">
      <div className="text-muted-foreground mb-0.5 tabular-nums">t = {formatClock(Number(label))}</div>
      {payload.map((p) => (
        <div key={p.name} className="flex items-center gap-1.5 tabular-nums">
          <span className="inline-block size-2 rounded-full" style={{ background: p.color }} />
          <span>{p.name}</span>
          <span className="ml-auto font-medium">{p.value} {unit}</span>
        </div>
      ))}
    </div>
  );
}

/** One measure per chart (no dual axis). */
export function LiveChart({ data, dataKey, name, unit, color }: {
  data: LivePoint[];
  dataKey: "wait" | "waiting";
  name: string;
  unit: string;
  color: string;
}) {
  return (
    <ResponsiveContainer width="100%" height={170}>
      <LineChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: -12 }}>
        <CartesianGrid stroke="#ededed" vertical={false} />
        <XAxis dataKey="t" type="number" domain={["dataMin", "dataMax"]} tickFormatter={formatClock} {...AXIS} />
        <YAxis {...AXIS} width={44} />
        <Tooltip content={<TooltipBox unit={unit} />} />
        <Line type="monotone" dataKey={dataKey} name={name} stroke={color} strokeWidth={2} dot={false} isAnimationActive={false} />
      </LineChart>
    </ResponsiveContainer>
  );
}

/** Direct label at the end of a line (series named at the end, no number on every point). */
function endLabel(count: number, text: string) {
  function EndLabel(p: { index?: number; x?: number | string; y?: number | string }) {
    if (p.index !== count - 1) return <g />;
    return <text x={Number(p.x) + 6} y={Number(p.y) + 4} fontSize={11} fill="#191919">{text}</text>;
  }
  return EndLabel;
}

export function CompareChart({ data }: {
  data: { t: number; fixed: number; adaptive: number }[];
}) {
  const last = data[data.length - 1];
  return (
    <div>
      <div className="mb-1 flex gap-4 text-xs">
        <span className="flex items-center gap-1.5"><span className="inline-block h-0.5 w-4" style={{ background: SERIES.fixed }} />Fixed-time (30 s / 30 s)</span>
        <span className="flex items-center gap-1.5"><span className="inline-block h-0.5 w-4" style={{ background: SERIES.adaptive }} />Adaptive (agents)</span>
      </div>
      <ResponsiveContainer width="100%" height={260}>
        <LineChart data={data} margin={{ top: 10, right: 90, bottom: 0, left: -8 }}>
          <CartesianGrid stroke="#ededed" vertical={false} />
          <XAxis dataKey="t" type="number" domain={[0, "dataMax"]} tickFormatter={formatClock} {...AXIS} />
          <YAxis {...AXIS} width={48} label={{ value: "avg wait (s)", angle: -90, position: "insideLeft", offset: 18, fontSize: 11, fill: "#666" }} />
          <Tooltip content={<TooltipBox unit="s" />} />
          <Line type="monotone" dataKey="fixed" name="Fixed-time" stroke={SERIES.fixed} strokeWidth={2} dot={false} isAnimationActive={false}
            label={endLabel(data.length, `Fixed ${last.fixed} s`)} />
          <Line type="monotone" dataKey="adaptive" name="Adaptive" stroke={SERIES.adaptive} strokeWidth={2} dot={false} isAnimationActive={false}
            label={endLabel(data.length, `Adaptive ${last.adaptive} s`)} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
