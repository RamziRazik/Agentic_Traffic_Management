"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { BotIcon, Loader2Icon, PauseIcon, PlayIcon, RotateCcwIcon, SkipForwardIcon, TrafficConeIcon } from "lucide-react";
import type { AgentMessage, Approach, Incident, Junction, Mode, Scenario, SimState } from "@/lib/api";
import { api, API_URL, APPROACH_NAMES, formatClock } from "@/lib/api";
import { congestion, LEVEL_COLOR, SERIES } from "@/lib/traffic";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { RoadMap } from "@/components/dashboard/road-map";
import { AgentLog } from "@/components/dashboard/agent-log";
import { IncidentPanel } from "@/components/dashboard/incident-panel";
import { ComparePanel } from "@/components/dashboard/compare-panel";
import { LiveChart, type LivePoint } from "@/components/dashboard/charts";

const SPEEDS = [5, 15, 30] as const; // simulated seconds per update (2 updates a second)
const MAX_POINTS = 400;

function Stat({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <div className="rounded-lg border px-3 py-2">
      <div className="text-muted-foreground text-[11px]">{label}</div>
      <div className="text-xl font-semibold tabular-nums">{value}</div>
      {hint && <div className="text-muted-foreground text-[10px]">{hint}</div>}
    </div>
  );
}

export default function Dashboard() {
  const [online, setOnline] = useState<boolean | null>(null);
  const [scenarios, setScenarios] = useState<Record<string, string>>({});
  const [state, setState] = useState<SimState | null>(null);
  const [messages, setMessages] = useState<AgentMessage[]>([]);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [points, setPoints] = useState<LivePoint[]>([]);
  const [scenario, setScenario] = useState<Scenario>("peak");
  const [mode, setMode] = useState<Mode>("adaptive");
  const [seed, setSeed] = useState(42);
  const [running, setRunning] = useState(false);
  const [speed, setSpeed] = useState<number>(15);
  const [busy, setBusy] = useState(false);
  const lastMsgId = useRef(0);
  const runningRef = useRef(false);
  const speedRef = useRef(speed);

  useEffect(() => {
    speedRef.current = speed;
  }, [speed]);

  const loadIncidents = useCallback(async () => setIncidents(await api.incidents()), []);

  const loadMessages = useCallback(async () => {
    const fresh = await api.messages(lastMsgId.current);
    if (fresh.length) {
      lastMsgId.current = Math.max(lastMsgId.current, fresh[fresh.length - 1].id);
      // two overlapping loads (e.g. React dev mode runs effects twice) must not add a message twice
      setMessages((prev) => {
        const seen = new Set(prev.map((m) => m.id));
        return [...prev, ...fresh.filter((m) => !seen.has(m.id))].slice(-1500);
      });
    }
  }, []);

  const applyState = useCallback((s: SimState) => {
    setState(s);
    setPoints((prev) => {
      if (prev.length && prev[prev.length - 1].t >= s.ticks) return prev;
      return [...prev, { t: s.ticks, wait: s.average_wait, waiting: s.vehicles_waiting }].slice(-MAX_POINTS);
    });
  }, []);

  const step = useCallback(async (ticks: number) => {
    const s = await api.step(ticks);
    applyState(s);
    if (s.mode === "adaptive") await loadMessages();
    return s;
  }, [applyState, loadMessages]);

  // first load
  useEffect(() => {
    (async () => {
      try {
        await api.health();
        setScenarios(await api.scenarios());
        const s = await api.state();
        setScenario(s.scenario);
        setMode(s.mode);
        setSeed(s.seed);
        applyState(s);
        await loadIncidents();
        await loadMessages();
        setOnline(true);
      } catch {
        setOnline(false);
      }
    })();
  }, [applyState, loadIncidents, loadMessages]);

  // run loop: one request at a time, about two updates a second
  useEffect(() => {
    runningRef.current = running;
    if (!running) return;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const tick = async () => {
      if (!runningRef.current) return;
      try {
        await step(speedRef.current);
      } catch (e) {
        toast.error("Step failed", { description: (e as Error).message });
        setRunning(false);
        return;
      }
      timer = setTimeout(tick, 500);
    };
    tick();
    return () => clearTimeout(timer);
  }, [running, step]);

  async function reset() {
    setRunning(false);
    setBusy(true);
    try {
      const s = await api.reset(scenario, mode, seed);
      lastMsgId.current = 0;
      setMessages([]);
      setPoints([]);
      applyState(s);
      await loadIncidents();
      toast.success(`New run: ${scenarios[scenario] ?? scenario}, ${mode === "adaptive" ? "adaptive (agents)" : "fixed-time"}`);
    } catch (e) {
      toast.error("Reset failed", { description: (e as Error).message });
    } finally {
      setBusy(false);
    }
  }

  async function stepOnce() {
    setBusy(true);
    try {
      await step(60);
    } catch (e) {
      toast.error("Step failed", { description: (e as Error).message });
    } finally {
      setBusy(false);
    }
  }

  async function incidentsChanged() {
    await loadIncidents();
    setState(await api.state());
  }

  if (online === false) {
    return (
      <main className="mx-auto max-w-xl p-10">
        <Card>
          <CardHeader>
            <CardTitle>Backend not reachable</CardTitle>
            <CardDescription>The dashboard could not reach the API at {API_URL}.</CardDescription>
          </CardHeader>
          <CardContent className="text-sm">
            Start it from the <code>backend</code> folder, then reload this page:
            <pre className="bg-muted mt-2 rounded p-2 text-xs">. .\dev.ps1{"\n"}uvicorn app.main:app --port 8000</pre>
          </CardContent>
        </Card>
      </main>
    );
  }

  if (!state || online === null) {
    return (
      <main className="text-muted-foreground flex h-screen items-center justify-center gap-2 text-sm">
        <Loader2Icon className="size-4 animate-spin" /> Connecting to the backend…
      </main>
    );
  }

  const changed = scenario !== state.scenario || mode !== state.mode || seed !== state.seed;
  const lineColor = state.mode === "adaptive" ? SERIES.adaptive : SERIES.fixed;

  return (
    <main className="mx-auto flex max-w-[1500px] flex-col gap-4 p-4 lg:p-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="bg-primary text-primary-foreground rounded-lg p-2"><TrafficConeIcon className="size-5" /></div>
          <div>
            <h1 className="text-lg leading-tight font-semibold">Intelligent Traffic Management and Coordination System</h1>
            <p className="text-muted-foreground text-xs">
              Three SPADE agents (Monitoring · Congestion Analysis · Signal Control) coordinating two linked intersections
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant="outline" className="tabular-nums">Run #{state.run_id}</Badge>
          <Badge variant="outline">{scenarios[state.scenario] ?? state.scenario}</Badge>
          <Badge className="text-white" style={{ background: lineColor }}>
            {state.mode === "adaptive" ? <><BotIcon data-icon="inline-start" />Adaptive (agents)</> : "Fixed-time 30 s / 30 s"}
          </Badge>
        </div>
      </header>

      <div className="grid gap-4 xl:grid-cols-[1fr_380px]">
        <div className="flex min-w-0 flex-col gap-4">
          <Card>
            <CardHeader>
              <CardTitle>Road network</CardTitle>
              <CardDescription>Queue bars are coloured by Agent 2&apos;s congestion level; hover an approach for details.</CardDescription>
              <CardAction className="text-muted-foreground flex items-center gap-3 text-[11px]">
                {(["Low", "Moderate", "High", "Severe"] as const).map((l) => (
                  <span key={l} className="flex items-center gap-1">
                    <span className="inline-block size-2.5 rounded-sm" style={{ background: LEVEL_COLOR[l] }} />{l}
                  </span>
                ))}
              </CardAction>
            </CardHeader>
            <CardContent>
              <RoadMap state={state} />
              <div className="mt-3 grid grid-cols-3 gap-2 md:grid-cols-6">
                <Stat label="Simulated time" value={formatClock(state.ticks)} />
                <Stat label="Average wait" value={`${state.average_wait} s`} hint="per vehicle" />
                <Stat label="Vehicles waiting" value={state.vehicles_waiting} />
                <Stat label="Throughput" value={state.throughput} hint="vehicles through" />
                <Stat label="Max queue" value={state.max_queue} />
                <Stat label="Spill-back blocks" value={state.blocked_by_spillback} hint="link full" />
              </div>
            </CardContent>
          </Card>

          <div className="grid gap-4 md:grid-cols-2">
            <Card size="sm">
              <CardHeader><CardTitle className="text-sm">Average wait per vehicle (s)</CardTitle></CardHeader>
              <CardContent><LiveChart data={points} dataKey="wait" name="Average wait" unit="s" color={lineColor} /></CardContent>
            </Card>
            <Card size="sm">
              <CardHeader><CardTitle className="text-sm">Vehicles waiting</CardTitle></CardHeader>
              <CardContent><LiveChart data={points} dataKey="waiting" name="Vehicles waiting" unit="" color={lineColor} /></CardContent>
            </Card>
          </div>
        </div>

        <div className="flex flex-col gap-4">
          <Card>
            <CardHeader>
              <CardTitle>Simulation</CardTitle>
              <CardDescription>Choose the traffic and the controller, then run.</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              <div className="flex flex-col gap-1 text-xs font-medium">
                Scenario
                <Select
                  value={scenario}
                  onValueChange={(v) => v && setScenario(v as Scenario)}
                  items={Object.entries(scenarios).map(([value, label]) => ({ value, label }))}
                >
                  <SelectTrigger className="w-full"><SelectValue /></SelectTrigger>
                  <SelectContent>
                    {Object.entries(scenarios).map(([value, label]) => (
                      <SelectItem key={value} value={value}>{label}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="grid grid-cols-[1fr_90px] gap-2">
                <div className="flex flex-col gap-1 text-xs font-medium">
                  Signal control
                  <ToggleGroup value={[mode]} onValueChange={(v) => v.length && setMode(v[0] as Mode)} variant="outline" className="w-full">
                    <ToggleGroupItem value="fixed" className="flex-1">Fixed-time</ToggleGroupItem>
                    <ToggleGroupItem value="adaptive" className="flex-1">Adaptive</ToggleGroupItem>
                  </ToggleGroup>
                </div>
                <label className="flex flex-col gap-1 text-xs font-medium">
                  Seed
                  <Input type="number" min={0} value={seed} onChange={(e) => setSeed(Math.max(0, Number(e.target.value) || 0))} />
                </label>
              </div>
              <Button onClick={reset} disabled={busy} variant={changed ? "default" : "outline"}>
                <RotateCcwIcon data-icon="inline-start" />{changed ? "Apply and start new run" : "Restart run"}
              </Button>
              <div className="grid grid-cols-[1fr_auto] gap-2">
                <Button onClick={() => setRunning((r) => !r)} disabled={busy || changed} variant={running ? "secondary" : "default"}>
                  {running ? <><PauseIcon data-icon="inline-start" />Pause</> : <><PlayIcon data-icon="inline-start" />Run</>}
                </Button>
                <Button onClick={stepOnce} disabled={busy || running || changed} variant="outline">
                  <SkipForwardIcon data-icon="inline-start" />+60 s
                </Button>
              </div>
              <div className="flex items-center justify-between text-xs">
                <span className="text-muted-foreground">Speed</span>
                <ToggleGroup value={[String(speed)]} onValueChange={(v) => v.length && setSpeed(Number(v[0]))} size="sm" variant="outline">
                  {SPEEDS.map((s) => <ToggleGroupItem key={s} value={String(s)}>×{s * 2}</ToggleGroupItem>)}
                </ToggleGroup>
              </div>
              {changed && <p className="text-[11px] text-amber-700">Settings changed: press “Apply” to start a new run with them.</p>}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Incident report</CardTitle>
              <CardDescription>Agent 1 reads it with Gemini (a keyword parser if Gemini is unavailable).</CardDescription>
            </CardHeader>
            <CardContent><IncidentPanel incidents={incidents} onChange={incidentsChanged} /></CardContent>
          </Card>
        </div>
      </div>

      <Card>
        <CardContent>
          <Tabs defaultValue="messages">
            <TabsList>
              <TabsTrigger value="messages">Agent messages (FIPA-ACL)</TabsTrigger>
              <TabsTrigger value="approaches">Approaches</TabsTrigger>
              <TabsTrigger value="compare">Fixed vs adaptive</TabsTrigger>
            </TabsList>
            <TabsContent value="messages" className="pt-2"><AgentLog messages={messages} /></TabsContent>
            <TabsContent value="approaches" className="pt-2"><ApproachTable state={state} /></TabsContent>
            <TabsContent value="compare" className="pt-2"><ComparePanel scenarios={scenarios} seed={seed} /></TabsContent>
          </Tabs>
        </CardContent>
      </Card>
    </main>
  );
}

function ApproachTable({ state }: { state: SimState }) {
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Junction</TableHead>
          <TableHead>Approach</TableHead>
          <TableHead>Signal</TableHead>
          <TableHead className="text-right">Queue</TableHead>
          <TableHead className="text-right">Average wait in queue</TableHead>
          <TableHead className="text-right">Score</TableHead>
          <TableHead>Congestion</TableHead>
          <TableHead>Incident</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {(["A", "B"] as Junction[]).flatMap((j) =>
          (["N", "S", "E", "W"] as Approach[]).map((a) => {
            const inter = state.intersections[j];
            const ap = inter.approaches[a];
            const { score, level } = congestion(ap);
            const green = inter.phase === (a === "N" || a === "S" ? "NS" : "EW");
            return (
              <TableRow key={j + a} className="tabular-nums">
                <TableCell>{j}</TableCell>
                <TableCell>{APPROACH_NAMES[a]}</TableCell>
                <TableCell>{green ? "Green" : "Red"}</TableCell>
                <TableCell className="text-right">{ap.queue}</TableCell>
                <TableCell className="text-right">{ap.waiting_time} s</TableCell>
                <TableCell className="text-right">{score}</TableCell>
                <TableCell>
                  <span className="flex items-center gap-1.5">
                    <span className="inline-block size-2.5 rounded-sm" style={{ background: LEVEL_COLOR[level] }} />{level}
                  </span>
                </TableCell>
                <TableCell>{ap.incident ? "Lane blocked" : "—"}</TableCell>
              </TableRow>
            );
          }),
        )}
      </TableBody>
    </Table>
  );
}
