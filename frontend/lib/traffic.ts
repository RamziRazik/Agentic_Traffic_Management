import type { Approach, ApproachState, Phase } from "./api";

// Same rule as Agent 2 (backend/app/agents/logic.py): score = queue*2 + wait/5 + 10*incident
export type Level = "Low" | "Moderate" | "High" | "Severe";

export function congestion(a: ApproachState): { score: number; level: Level } {
  const score = a.queue * 2 + a.waiting_time / 5 + (a.incident ? 10 : 0);
  const level: Level = score < 10 ? "Low" : score < 20 ? "Moderate" : score < 40 ? "High" : "Severe";
  return { score: Math.round(score * 10) / 10, level };
}

// Status colours (reserved for state; always shown with a text label)
export const LEVEL_COLOR: Record<Level, string> = {
  Low: "#0aac23",
  Moderate: "#fbb315",
  High: "#f18a59",
  Severe: "#dc3c3d",
};

// Series colours for fixed vs adaptive (categorical slots 1 and 2, validated pair)
export const SERIES = { adaptive: "#257de0", fixed: "#f47230" } as const;

export function phaseOf(approach: Approach): "NS" | "EW" {
  return approach === "N" || approach === "S" ? "NS" : "EW";
}

export function isGreen(phase: Phase, approach: Approach): boolean {
  return phase === phaseOf(approach);
}

export const PERFORMATIVE_STYLE: Record<string, string> = {
  inform: "bg-sky-100 text-sky-900",
  propose: "bg-violet-100 text-violet-900",
  "accept-proposal": "bg-emerald-100 text-emerald-900",
  "reject-proposal": "bg-rose-100 text-rose-900",
  request: "bg-amber-100 text-amber-900",
};

export const AGENT_LABEL: Record<string, string> = {
  monitor: "Agent 1 · Monitoring",
  congestion: "Agent 2 · Congestion",
  signal: "Agent 3 · Signal",
};
