"use client";

import { useState } from "react";
import { toast } from "sonner";
import { Loader2Icon, PlayIcon } from "lucide-react";
import type { Comparison, Scenario } from "@/lib/api";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { CompareChart } from "./charts";
import { cn } from "@/lib/utils";

const ORDER: Scenario[] = ["normal", "peak", "uneven", "incident"];

export function ComparePanel({ scenarios, seed }: { scenarios: Record<string, string>; seed: number }) {
  const [results, setResults] = useState<Partial<Record<Scenario, Comparison>>>({});
  const [selected, setSelected] = useState<Scenario>("peak");
  const [running, setRunning] = useState<Scenario | null>(null);

  async function run(list: Scenario[]) {
    for (const s of list) {
      setRunning(s);
      try {
        const r = await api.compare(s, seed);
        setResults((prev) => ({ ...prev, [s]: r }));
        setSelected(s);
      } catch (e) {
        toast.error(`Comparison failed for ${s}`, { description: (e as Error).message });
        break;
      }
    }
    setRunning(null);
  }

  const current = results[selected];

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-2">
        {ORDER.map((s) => (
          <Button key={s} size="sm" variant={selected === s ? "default" : "outline"} onClick={() => (results[s] ? setSelected(s) : run([s]))}
            disabled={running !== null}>
            {running === s ? <Loader2Icon className="animate-spin" data-icon="inline-start" /> : null}
            {scenarios[s] ?? s}
          </Button>
        ))}
        <Button size="sm" variant="secondary" onClick={() => run(ORDER)} disabled={running !== null}>
          <PlayIcon data-icon="inline-start" />Run all four
        </Button>
        <span className="text-muted-foreground text-xs">30 simulated minutes each, seed {seed}: the same cars arrive in both modes.</span>
      </div>

      {current ? (
        <CompareChart data={current.series} />
      ) : (
        <div className="text-muted-foreground flex h-[260px] items-center justify-center rounded-lg border border-dashed text-sm">
          {running ? "Running fixed-time and adaptive side by side…" : "Pick a scenario to run fixed-time and adaptive control on the same traffic."}
        </div>
      )}

      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Scenario</TableHead>
            <TableHead className="text-right">Avg wait fixed</TableHead>
            <TableHead className="text-right">Avg wait adaptive</TableHead>
            <TableHead className="text-right">Change</TableHead>
            <TableHead className="text-right">Max queue F / A</TableHead>
            <TableHead className="text-right">Throughput F / A</TableHead>
            <TableHead className="text-right">Waiting at end F / A</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {ORDER.map((s) => {
            const r = results[s];
            return (
              <TableRow key={s} className={cn("cursor-pointer tabular-nums", selected === s && "bg-muted/50")} onClick={() => r && setSelected(s)}>
                <TableCell className="font-medium">{scenarios[s] ?? s}</TableCell>
                {r ? (
                  <>
                    <TableCell className="text-right">{r.fixed.average_wait} s</TableCell>
                    <TableCell className="text-right">{r.adaptive.average_wait} s</TableCell>
                    <TableCell className={cn("text-right font-semibold", r.change_percent < 0 ? "text-emerald-700" : "text-rose-700")}>
                      {r.change_percent > 0 ? "+" : ""}{r.change_percent}%
                    </TableCell>
                    <TableCell className="text-right">{r.fixed.max_queue} / {r.adaptive.max_queue}</TableCell>
                    <TableCell className="text-right">{r.fixed.throughput} / {r.adaptive.throughput}</TableCell>
                    <TableCell className="text-right">{r.fixed.vehicles_waiting} / {r.adaptive.vehicles_waiting}</TableCell>
                  </>
                ) : (
                  <TableCell colSpan={6} className="text-muted-foreground text-right text-xs">
                    {running === s ? "running…" : "not run yet"}
                  </TableCell>
                )}
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
    </div>
  );
}
