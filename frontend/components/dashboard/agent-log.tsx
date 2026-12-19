"use client";

import { useMemo, useState } from "react";
import type { AgentMessage } from "@/lib/api";
import { formatClock } from "@/lib/api";
import { AGENT_LABEL, PERFORMATIVE_STYLE } from "@/lib/traffic";
import { Badge } from "@/components/ui/badge";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { cn } from "@/lib/utils";

type Content = Record<string, unknown>;

function num(v: unknown) {
  return typeof v === "number" ? v : 0;
}

/** One-line, human summary of a message body. */
function describe(m: AgentMessage): string {
  const c = m.content as Content;
  switch (c.message_type) {
    case "TRAFFIC_STATE": {
      const aps = (c.approaches ?? {}) as Record<string, Content>;
      const parts = Object.entries(aps).map(([k, v]) => `${k} ${num(v.queue)}${v.incident ? "⚠" : ""}`);
      return `Queues ${parts.join(" · ")}`;
    }
    case "CONGESTION_REPORT": {
      const d = (c.phase_demand ?? {}) as Content;
      const severe = (c.severe as string[] | undefined) ?? [];
      const link = c.outgoing_link as Content | null;
      return [
        `Green needed NS ${num(d.NS)} s / EW ${num(d.EW)} s`,
        severe.length ? `Severe: ${severe.join(", ")}` : null,
        link?.risk ? `spill-back risk to ${String(link.downstream)}` : null,
      ].filter(Boolean).join(" · ");
    }
    case "TIMING_PROPOSAL":
    case "SIGNAL_PLAN":
      return `NS ${num(c.NS)} s / EW ${num(c.EW)} s (cycle ${num(c.cycle) || num(c.NS) + num(c.EW) + 4} s)${c.reason ? ` - ${String(c.reason)}` : ""}`;
    case "ACCEPT":
      return `Accepted - ${String(c.reason ?? "")}`;
    case "REJECT": {
      const k = c.constraint as Content | null;
      const rule = k ? ` (${String(k.phase)} ${k.min != null ? `≥ ${num(k.min)}` : `≤ ${num(k.max)}`} s)` : "";
      return `Rejected${rule} - ${String(c.reason ?? "")}`;
    }
    case "PLAN_APPLIED":
      return c.applied === false ? `Not applied - ${String(c.reason ?? "")}` : `Applied NS ${num(c.NS)} s / EW ${num(c.EW)} s`;
    default:
      return JSON.stringify(c).slice(0, 140);
  }
}

export function AgentLog({ messages }: { messages: AgentMessage[] }) {
  const [junction, setJunction] = useState<string[]>(["all"]);
  const filter = junction[0] ?? "all";

  const conversations = useMemo(() => {
    const groups = new Map<string, AgentMessage[]>();
    for (const m of messages) {
      if (filter !== "all" && !m.conversation_id.startsWith(filter)) continue;
      const list = groups.get(m.conversation_id) ?? [];
      list.push(m);
      groups.set(m.conversation_id, list);
    }
    return [...groups.entries()].reverse().slice(0, 30);
  }, [messages, filter]);

  const rejects = messages.filter((m) => m.content.message_type === "REJECT").length;
  const decisions = messages.filter((m) => m.content.message_type === "SIGNAL_PLAN").length;

  return (
    <div className="flex h-full flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="text-muted-foreground text-xs tabular-nums">
          {messages.length} messages · {decisions} plans agreed · {rejects} proposals rejected
        </div>
        <ToggleGroup value={junction} onValueChange={(v) => v.length && setJunction(v as string[])} size="sm" variant="outline">
          <ToggleGroupItem value="all">Both</ToggleGroupItem>
          <ToggleGroupItem value="A">A</ToggleGroupItem>
          <ToggleGroupItem value="B">B</ToggleGroupItem>
        </ToggleGroup>
      </div>
      <div className="max-h-[520px] min-h-[200px] space-y-3 overflow-y-auto pr-1">
        {conversations.length === 0 && (
          <p className="text-muted-foreground py-10 text-center text-sm">
            No agent messages yet. Choose <b>Adaptive</b> mode and press <b>Run</b>: the agents talk at the end of every signal cycle.
          </p>
        )}
        {conversations.map(([conv, list]) => {
          const rejected = list.some((m) => m.content.message_type === "REJECT");
          return (
            <div key={conv} className="rounded-lg border p-2.5">
              <div className="mb-1.5 flex items-center justify-between text-xs">
                <span className="font-medium">
                  Junction {conv.split("-")[0]} · cycle end {formatClock(Number(conv.split("-t")[1] ?? 0))}
                </span>
                {rejected && <Badge variant="outline">negotiated</Badge>}
              </div>
              <ol className="space-y-1">
                {list.map((m) => (
                  <li key={m.id} className="grid grid-cols-[150px_1fr] gap-2 text-xs leading-snug">
                    <div className="flex flex-col gap-0.5">
                      <span className="text-muted-foreground">
                        {AGENT_LABEL[m.sender]?.split(" · ")[1] ?? m.sender} → {AGENT_LABEL[m.receiver]?.split(" · ")[1] ?? m.receiver}
                      </span>
                      <span className={cn("w-fit rounded px-1.5 py-px font-mono text-[10px]", PERFORMATIVE_STYLE[m.performative] ?? "bg-muted")}>
                        {m.performative}
                      </span>
                    </div>
                    <div>
                      <span className="font-mono text-[10px] font-semibold">{m.content.message_type}</span>
                      <p className="text-muted-foreground">{describe(m)}</p>
                    </div>
                  </li>
                ))}
              </ol>
            </div>
          );
        })}
      </div>
    </div>
  );
}
