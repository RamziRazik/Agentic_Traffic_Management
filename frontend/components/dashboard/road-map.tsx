"use client";

import type { Approach, Junction, SimState } from "@/lib/api";
import { APPROACH_NAMES } from "@/lib/api";
import { congestion, isGreen, LEVEL_COLOR } from "@/lib/traffic";

// Geometry (SVG units). Traffic keeps left (Sri Lanka): eastbound uses the upper lane.
const W = 900;
const H = 380;
const CY = 200;
const ROAD = 60;
const HALF = ROAD / 2;
const CENTERS: Record<Junction, number> = { A: 250, B: 650 };
const PX_PER_VEH = 5;

type Lane = { x: number; y: number; w: number; h: number; room: number; dir: "up" | "down" | "left" | "right" };

/** Where the queue of an approach grows from (the stop line) and in which direction. */
function lane(cx: number, approach: Approach, junction: Junction): Lane {
  const middleRoom = (CENTERS.B - CENTERS.A - ROAD) / 2 - 8;
  switch (approach) {
    case "N": // from the north, heading south, keeps left = east side
      return { x: cx + 3, y: CY - HALF, w: 24, h: 0, room: CY - HALF - 24, dir: "up" };
    case "S":
      return { x: cx - 27, y: CY + HALF, w: 24, h: 0, room: H - CY - HALF - 8, dir: "down" };
    case "W": // from the west, heading east, upper lane
      return { x: cx - HALF, y: CY - 27, w: 0, h: 24, room: junction === "A" ? cx - HALF - 8 : middleRoom, dir: "left" };
    case "E":
      return { x: cx + HALF, y: CY + 3, w: 0, h: 24, room: junction === "B" ? W - cx - HALF - 8 : middleRoom, dir: "right" };
  }
}

function QueueBar({ j, a, state }: { j: Junction; a: Approach; state: SimState }) {
  const cx = CENTERS[j];
  const inter = state.intersections[j];
  const ap = inter.approaches[a];
  const { level } = congestion(ap);
  const L = lane(cx, a, j);
  const len = Math.min(ap.queue * PX_PER_VEH, L.room);
  const overflow = ap.queue * PX_PER_VEH > L.room;
  const color = LEVEL_COLOR[level];
  let rect: { x: number; y: number; w: number; h: number };
  let label: { x: number; y: number; anchor: "start" | "middle" | "end" };
  switch (L.dir) {
    case "up":
      rect = { x: L.x, y: L.y - len, w: L.w, h: len };
      // count sits in the lane just past the end of the queue, clear of the signal lamp
      label = { x: L.x + L.w / 2, y: L.y - len - 5, anchor: "middle" };
      break;
    case "down":
      rect = { x: L.x, y: L.y, w: L.w, h: len };
      label = { x: L.x + L.w / 2, y: L.y + len + 14, anchor: "middle" };
      break;
    case "left":
      rect = { x: L.x - len, y: L.y, w: len, h: L.h };
      label = { x: L.x - len - 5, y: L.y + L.h / 2 + 4, anchor: "end" };
      break;
    case "right":
      rect = { x: L.x, y: L.y, w: len, h: L.h };
      label = { x: L.x + len + 5, y: L.y + L.h / 2 + 4, anchor: "start" };
      break;
  }
  const green = isGreen(inter.phase, a);
  // stop line + signal lamp
  const stop =
    L.dir === "up" ? { x1: L.x, y1: L.y, x2: L.x + L.w, y2: L.y }
    : L.dir === "down" ? { x1: L.x, y1: L.y, x2: L.x + L.w, y2: L.y }
    : L.dir === "left" ? { x1: L.x, y1: L.y, x2: L.x, y2: L.y + L.h }
    : { x1: L.x, y1: L.y, x2: L.x, y2: L.y + L.h };
  const lamp =
    L.dir === "up" ? { x: L.x + L.w + 12, y: L.y - 8 }
    : L.dir === "down" ? { x: L.x - 12, y: L.y + 8 }
    : L.dir === "left" ? { x: L.x - 8, y: L.y - 12 }
    : { x: L.x + 8, y: L.y + L.h + 12 };

  return (
    <g>
      <title>
        {`Junction ${j}, ${APPROACH_NAMES[a]} approach: ${ap.queue} vehicles queued, average wait in queue ${ap.waiting_time} s, congestion ${level}${ap.incident ? ", INCIDENT (lane blocked)" : ""}; signal ${green ? "green" : "red"}`}
      </title>
      {len > 0 && <rect x={rect.x} y={rect.y} width={rect.w} height={rect.h} rx={3} fill={color} opacity={0.9} />}
      {/* larger invisible hit area for the tooltip */}
      <rect
        x={L.dir === "left" ? L.x - L.room : L.dir === "right" ? L.x : L.x}
        y={L.dir === "up" ? L.y - L.room : L.dir === "down" ? L.y : L.y}
        width={L.dir === "left" || L.dir === "right" ? L.room : L.w}
        height={L.dir === "up" || L.dir === "down" ? L.room : L.h}
        fill="transparent"
      />
      <line {...stop} stroke={green ? "#0aac23" : "#dc3c3d"} strokeWidth={4} strokeLinecap="round" />
      <circle cx={lamp.x} cy={lamp.y} r={6} fill={green ? "#0aac23" : "#dc3c3d"} stroke="#fff" strokeWidth={2} />
      <text x={label.x} y={label.y} textAnchor={label.anchor} className="fill-foreground text-[11px] font-semibold tabular-nums">
        {ap.queue}
        {overflow ? "+" : ""}
      </text>
      {ap.incident && <IncidentMark x={lamp.x + (L.dir === "left" || L.dir === "right" ? 0 : L.dir === "up" ? 18 : -18)} y={lamp.y + (L.dir === "left" ? -20 : L.dir === "right" ? 20 : 0)} />}
    </g>
  );
}

function IncidentMark({ x, y }: { x: number; y: number }) {
  return (
    <g transform={`translate(${x},${y})`}>
      <path d="M0,-10 L10,8 L-10,8 Z" fill="#dc3c3d" stroke="#fff" strokeWidth={1.5} strokeLinejoin="round" />
      <text y={6} textAnchor="middle" className="fill-white text-[11px] font-bold">!</text>
    </g>
  );
}

export function RoadMap({ state }: { state: SimState }) {
  const ab = state.links["A->B"];
  const ba = state.links["B->A"];
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full select-none" role="img"
      aria-label="Two linked intersections with queues and signal states">
      {/* roads */}
      <rect x={0} y={CY - HALF} width={W} height={ROAD} fill="#d4d4d4" />
      {(["A", "B"] as Junction[]).map((j) => (
        <rect key={j} x={CENTERS[j] - HALF} y={0} width={ROAD} height={H} fill="#d4d4d4" />
      ))}
      {/* centre lines */}
      <line x1={0} y1={CY} x2={W} y2={CY} stroke="#fff" strokeWidth={2} strokeDasharray="10 8" />
      {(["A", "B"] as Junction[]).map((j) => (
        <line key={j} x1={CENTERS[j]} y1={0} x2={CENTERS[j]} y2={H} stroke="#fff" strokeWidth={2} strokeDasharray="10 8" />
      ))}
      {/* junction boxes */}
      {(["A", "B"] as Junction[]).map((j) => {
        const inter = state.intersections[j];
        const cx = CENTERS[j];
        const phaseText = inter.phase === "ALL_RED" ? "All red" : `${inter.phase} green`;
        return (
          <g key={j}>
            <rect x={cx - HALF} y={CY - HALF} width={ROAD} height={ROAD} fill="#bdbdbd" />
            <text x={cx} y={CY + 5} textAnchor="middle" className="fill-foreground text-[15px] font-bold">{j}</text>
            <g transform={`translate(${cx + HALF + 14}, ${22})`}>
              <text className="fill-foreground text-[13px] font-semibold">Junction {j}</text>
              <text y={17} className="fill-muted-foreground text-[11px] tabular-nums">
                {phaseText} · {inter.phase_remaining}s left
              </text>
              <text y={32} className="fill-muted-foreground text-[11px] tabular-nums">
                Plan NS {inter.plan.NS}s / EW {inter.plan.EW}s · cycle {inter.cycle_length}s
              </text>
            </g>
          </g>
        );
      })}
      {/* link labels */}
      <text x={(CENTERS.A + CENTERS.B) / 2} y={CY - HALF - 10} textAnchor="middle" className="fill-muted-foreground text-[11px] tabular-nums">
        A → B link: {ab?.occupancy ?? 0}/{ab?.capacity ?? 20} vehicles ({ab?.in_transit ?? 0} moving) →
      </text>
      <text x={(CENTERS.A + CENTERS.B) / 2} y={CY + HALF + 18} textAnchor="middle" className="fill-muted-foreground text-[11px] tabular-nums">
        ← B → A link: {ba?.occupancy ?? 0}/{ba?.capacity ?? 20} vehicles ({ba?.in_transit ?? 0} moving)
      </text>
      {(["A", "B"] as Junction[]).flatMap((j) =>
        (["N", "S", "E", "W"] as Approach[]).map((a) => <QueueBar key={j + a} j={j} a={a} state={state} />),
      )}
      {/* compass */}
      <g transform={`translate(${W - 30}, ${H - 40})`} className="fill-muted-foreground text-[10px]">
        <text textAnchor="middle" y={-14}>N</text>
        <line x1={0} y1={-10} x2={0} y2={10} stroke="currentColor" className="stroke-muted-foreground" />
      </g>
    </svg>
  );
}
