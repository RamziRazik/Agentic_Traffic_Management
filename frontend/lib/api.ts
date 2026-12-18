// Typed client for the FastAPI backend (backend/app/main.py).

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Mode = "fixed" | "adaptive";
export type Scenario = "normal" | "peak" | "uneven" | "incident";
export type Approach = "N" | "S" | "E" | "W";
export type Junction = "A" | "B";
export type Phase = "NS" | "EW" | "ALL_RED";

export interface ApproachState {
  queue: number;
  waiting_time: number;
  incident: boolean;
}

export interface IntersectionState {
  phase: Phase;
  phase_remaining: number;
  plan: { NS: number; EW: number };
  cycle_length: number;
  approaches: Record<Approach, ApproachState>;
}

export interface Summary {
  scenario: Scenario;
  mode: Mode;
  seed: number;
  ticks: number;
  average_wait: number;
  vehicles_waiting: number;
  max_queue: number;
  throughput: number;
  blocked_by_spillback: number;
}

export interface SimState extends Summary {
  run_id: number;
  intersections: Record<Junction, IntersectionState>;
  links: Record<string, { in_transit: number; occupancy: number; capacity: number }>;
}

export interface AgentMessage {
  id: number;
  run_id: number;
  tick: number | null;
  sender: string;
  receiver: string;
  performative: string;
  conversation_id: string;
  content: Record<string, unknown> & { message_type: string };
}

export interface Incident {
  id: number;
  intersection: Junction;
  approach: Approach;
  lanes_blocked: number;
  severity: "Low" | "Medium" | "High";
  source: "gemini" | "fallback" | "scenario" | "manual";
  raw_text: string | null;
  summary?: string;
  note?: string;
}

export interface Comparison {
  scenario: Scenario;
  label: string;
  seed: number;
  ticks: number;
  fixed: Summary;
  adaptive: Summary;
  change_percent: number;
  series: { t: number; fixed: number; adaptive: number; fixed_waiting: number; adaptive_waiting: number }[];
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
    cache: "no-store",
  });
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") detail = body.detail;
      else if (Array.isArray(body.detail)) detail = body.detail.map((d: { msg: string }) => d.msg).join("; ");
    } catch {
      /* keep the status text */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

const post = <T,>(path: string, body: unknown = {}) => call<T>(path, { method: "POST", body: JSON.stringify(body) });

export const api = {
  health: () => call<{ status: string; agents_running: boolean }>("/health"),
  scenarios: () => call<Record<Scenario, string>>("/scenarios"),
  state: () => call<SimState>("/simulation/state"),
  reset: (scenario: Scenario, mode: Mode, seed: number) => post<SimState>("/simulation/reset", { scenario, mode, seed }),
  step: (ticks: number) => post<SimState>("/simulation/step", { ticks }),
  messages: (afterId: number) => call<AgentMessage[]>(`/agents/messages?after_id=${afterId}&limit=500`),
  incidents: () => call<Incident[]>("/incidents"),
  reportIncident: (text: string) => post<Incident>("/incidents", { text }),
  clearIncident: (id: number) => post<Incident[]>(`/incidents/${id}/clear`),
  compare: (scenario: Scenario, seed: number, ticks = 1800) =>
    post<Comparison>("/evaluation/compare", { scenario, seed, ticks, sample_every: 60 }),
};

export const APPROACH_NAMES: Record<Approach, string> = { N: "North", S: "South", E: "East", W: "West" };

export function formatClock(seconds: number): string {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}
