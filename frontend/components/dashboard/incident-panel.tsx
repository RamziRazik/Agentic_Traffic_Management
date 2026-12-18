"use client";

import { useState } from "react";
import { toast } from "sonner";
import { Loader2Icon, SparklesIcon, TextSearchIcon, XIcon } from "lucide-react";
import type { Incident } from "@/lib/api";
import { api, APPROACH_NAMES } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";

const EXAMPLES = [
  "Lorry broken down on the east side of junction A, one lane blocked",
  "Serious crash with injuries at the northern entrance of junction B",
  "A bus has stopped coming into the first junction from the west",
  "Eastbound traffic at the second junction is held up by road works",
];

function SourceBadge({ source }: { source: Incident["source"] }) {
  if (source === "gemini")
    return <Badge className="bg-violet-600 text-white"><SparklesIcon data-icon="inline-start" />Gemini</Badge>;
  if (source === "fallback")
    return <Badge variant="secondary"><TextSearchIcon data-icon="inline-start" />Keyword fallback</Badge>;
  return <Badge variant="outline">{source === "scenario" ? "Scenario" : "Manual"}</Badge>;
}

export function IncidentPanel({
  incidents,
  onChange,
}: {
  incidents: Incident[];
  onChange: () => Promise<void> | void;
}) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [last, setLast] = useState<Incident | null>(null);

  async function submit() {
    setBusy(true);
    try {
      const result = await api.reportIncident(text.trim());
      setLast(result);
      setText("");
      toast.success(`Incident at junction ${result.intersection}, ${APPROACH_NAMES[result.approach]} approach`, {
        description: result.source === "gemini" ? "Read by Gemini" : result.note,
      });
      await onChange();
    } catch (e) {
      toast.error("Could not read the report", { description: (e as Error).message });
    } finally {
      setBusy(false);
    }
  }

  async function clear(id: number) {
    try {
      await api.clearIncident(id);
      if (last?.id === id) setLast(null);
      await onChange();
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  return (
    <div className="flex flex-col gap-3">
      <Textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder="Describe the incident in plain English, e.g. “Lorry broken down on the east side of junction A”"
        rows={3}
        maxLength={500}
      />
      <div className="flex flex-wrap gap-1.5">
        {EXAMPLES.map((ex) => (
          <button
            key={ex}
            type="button"
            onClick={() => setText(ex)}
            className="hover:bg-muted rounded-md border px-2 py-1 text-left text-[11px] text-muted-foreground"
          >
            {ex}
          </button>
        ))}
      </div>
      <Button onClick={submit} disabled={busy || text.trim().length < 5}>
        {busy ? <Loader2Icon className="animate-spin" data-icon="inline-start" /> : <SparklesIcon data-icon="inline-start" />}
        {busy ? "Agent 1 is reading the report…" : "Report incident to Agent 1"}
      </Button>

      {last && (
        <div className="rounded-lg border bg-muted/40 p-3 text-xs">
          <div className="mb-1.5 flex items-center justify-between">
            <span className="font-medium">Last report understood as</span>
            <SourceBadge source={last.source} />
          </div>
          <dl className="grid grid-cols-[90px_1fr] gap-y-0.5">
            <dt className="text-muted-foreground">Junction</dt><dd>{last.intersection}</dd>
            <dt className="text-muted-foreground">Approach</dt><dd>{APPROACH_NAMES[last.approach]} ({last.approach})</dd>
            <dt className="text-muted-foreground">Lanes blocked</dt><dd>{last.lanes_blocked}</dd>
            <dt className="text-muted-foreground">Severity</dt><dd>{last.severity}</dd>
            {last.summary && (<><dt className="text-muted-foreground">Summary</dt><dd>{last.summary}</dd></>)}
            {last.note && (<><dt className="text-muted-foreground">Note</dt><dd>{last.note}</dd></>)}
          </dl>
        </div>
      )}

      <div>
        <div className="mb-1.5 text-xs font-medium">Active incidents ({incidents.length})</div>
        {incidents.length === 0 ? (
          <p className="text-muted-foreground text-xs">None. Roads are clear.</p>
        ) : (
          <ul className="space-y-1.5">
            {incidents.map((i) => (
              <li key={i.id} className="flex items-start justify-between gap-2 rounded-md border p-2 text-xs">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="font-medium">
                      {i.intersection} · {APPROACH_NAMES[i.approach]} · {i.severity}
                    </span>
                    <SourceBadge source={i.source} />
                  </div>
                  {i.raw_text && <p className="text-muted-foreground mt-0.5 truncate">{i.raw_text}</p>}
                </div>
                <Button size="icon-xs" variant="ghost" onClick={() => clear(i.id)} aria-label="Clear incident">
                  <XIcon />
                </Button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
