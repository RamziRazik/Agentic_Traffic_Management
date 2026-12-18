"""The live simulation run that the dashboard controls, and the fixed vs adaptive comparison."""
from __future__ import annotations

import threading

from fastapi import HTTPException

from app import db
from app.api.schemas import CompareRequest, ResetRequest
from app.simulation import SCENARIOS, Simulator


class Runtime:
    """The single simulation the dashboard controls."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.conn = None
        self.sim: Simulator | None = None
        self.run_id: int | None = None
        self.platform = None
        self.message_cursor = 0   # platform messages already saved to SQLite

    def agents(self):
        if self.platform is None:
            from app.agents.platform import get_platform   # starts SPADE on first use
            self.platform = get_platform()
        return self.platform

    def reset(self, req: ResetRequest) -> dict:
        with self.lock:
            if self.sim is not None and self.run_id is not None:
                db.save_run_summary(self.conn, self.run_id, self.sim.summary())
            self.sim = Simulator(req.scenario, req.seed, req.mode)
            if req.mode == "adaptive":
                platform = self.agents()
                platform.new_run()
                platform.sim = self.sim
                self.message_cursor = len(platform.messages)
            self.run_id = db.create_run(self.conn, req.scenario, req.mode, req.seed)
            for inter, approach in SCENARIOS[req.scenario]["incidents"]:
                db.add_incident(self.conn, self.run_id, inter, approach, 1, "Medium", "scenario",
                                "scenario incident: one lane blocked")
            return self.state()

    def add_incident(self, text: str) -> dict:
        """Agent 1 reads the report (Gemini or fallback); in fixed mode the same analysis runs directly."""
        from app.agents.incident_analysis import IncidentParseError, analyse
        with self.lock:
            try:
                if self.sim.mode == "adaptive":
                    result = self.agents().report_incident(self.sim, text)
                else:
                    result = analyse(text)
            except IncidentParseError as error:
                raise HTTPException(422, f"Could not read the incident report: {error}") from None
            incident = result["incident"]
            self.sim.set_incident(incident.intersection, incident.approach, active=True)
            incident_id = db.add_incident(self.conn, self.run_id, incident.intersection, incident.approach,
                                          incident.lanes_blocked, incident.severity, result["source"], text)
            return {"id": incident_id, **incident.model_dump(), "source": result["source"], "note": result["note"]}

    def clear_incident(self, incident_id: int) -> list[dict]:
        with self.lock:
            row = db.get_incident(self.conn, incident_id)
            if not row or row["run_id"] != self.run_id or not row["active"]:
                raise HTTPException(404, "No active incident with this id in the current run")
            db.clear_incident(self.conn, incident_id)
            remaining = db.active_incidents(self.conn, self.run_id)
            still_blocked = any(r["intersection"] == row["intersection"] and r["approach"] == row["approach"]
                                for r in remaining)
            self.sim.set_incident(row["intersection"], row["approach"], active=still_blocked)
            return remaining

    def compare(self, req: CompareRequest) -> dict:
        """Runs the same traffic (scenario + seed) with fixed timing and with the agents, side by side.

        Separate simulators are used, so the live run is not changed; the agents' demand history
        is cleared before and after, and their comparison messages are not added to the live log.
        """
        with self.lock:
            platform = self.agents()
            fixed = Simulator(req.scenario, req.seed, "fixed")
            adaptive = Simulator(req.scenario, req.seed, "adaptive")
            platform.new_run()
            series = [{"t": 0, "fixed": 0.0, "adaptive": 0.0, "fixed_waiting": 0, "adaptive_waiting": 0}]
            done = 0
            while done < req.ticks:
                n = min(req.sample_every, req.ticks - done)
                fixed.run(n)
                platform.run_adaptive(adaptive, n)
                done += n
                f, a = fixed.summary(), adaptive.summary()
                series.append({"t": done, "fixed": f["average_wait"], "adaptive": a["average_wait"],
                               "fixed_waiting": f["vehicles_waiting"], "adaptive_waiting": a["vehicles_waiting"]})
            platform.new_run()
            self.message_cursor = len(platform.messages)
            if self.sim is not None:
                platform.sim = self.sim
            for sim in (fixed, adaptive):
                run_id = db.create_run(self.conn, req.scenario, sim.mode, req.seed)
                db.save_run_summary(self.conn, run_id, sim.summary())
            f, a = fixed.summary(), adaptive.summary()
            change = round(100 * (a["average_wait"] - f["average_wait"]) / f["average_wait"], 1) \
                if f["average_wait"] else 0.0
            return {"scenario": req.scenario, "label": SCENARIOS[req.scenario]["label"], "seed": req.seed,
                    "ticks": req.ticks, "fixed": f, "adaptive": a, "change_percent": change, "series": series}

    def step(self, ticks: int) -> dict:
        with self.lock:
            if self.sim.mode == "adaptive":
                platform = self.agents()
                platform.run_adaptive(self.sim, ticks)
                for m in platform.take_messages(self.message_cursor):
                    db.log_message(self.conn, self.run_id, m["tick"], m["sender"], m["receiver"],
                                   m["performative"], m["conversation_id"],
                                   {"message_type": m["message_type"], **m["content"]}, commit=False)
                self.message_cursor = len(platform.messages)
            else:
                self.sim.run(ticks)
            db.save_run_summary(self.conn, self.run_id, self.sim.summary())
            return self.state()

    def state(self) -> dict:
        return {"run_id": self.run_id, **self.sim.state()}


runtime = Runtime()
