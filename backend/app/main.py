from __future__ import annotations

import threading
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app import config, db
from app.simulation import SCENARIOS, Simulator

ScenarioName = Literal["normal", "peak", "uneven", "incident"]


class ResetRequest(BaseModel):
    scenario: ScenarioName = "normal"
    seed: int = Field(config.DEFAULT_SEED, ge=0)
    mode: Literal["fixed", "adaptive"] = "fixed"


class StepRequest(BaseModel):
    ticks: int = Field(1, ge=1, le=600)


class IncidentRequest(BaseModel):
    text: str = Field(min_length=5, max_length=500)


class CompareRequest(BaseModel):
    scenario: ScenarioName = "peak"
    seed: int = Field(config.DEFAULT_SEED, ge=0)
    ticks: int = Field(1800, ge=300, le=3600)
    sample_every: int = Field(60, ge=10, le=600)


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


@asynccontextmanager
async def lifespan(app: FastAPI):
    runtime.conn = db.connect(app.state.db_path)
    runtime.reset(ResetRequest())
    yield
    runtime.conn.close()


app = FastAPI(title="Intelligent Traffic Management and Coordination System", lifespan=lifespan)
app.state.db_path = config.DB_PATH
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "agents_running": runtime.platform is not None}


@app.get("/scenarios")
def scenarios() -> dict:
    return {name: s["label"] for name, s in SCENARIOS.items()}


@app.get("/simulation/state")
def simulation_state() -> dict:
    return runtime.state()


@app.post("/simulation/reset")
def simulation_reset(req: ResetRequest) -> dict:
    return runtime.reset(req)


@app.post("/simulation/step")
def simulation_step(req: StepRequest) -> dict:
    return runtime.step(req.ticks)


@app.post("/evaluation/compare")
def evaluation_compare(req: CompareRequest) -> dict:
    """Fixed-time vs adaptive on the same traffic; average wait sampled every ``sample_every`` s."""
    return runtime.compare(req)


@app.post("/incidents")
def report_incident(req: IncidentRequest) -> dict:
    """A plain-English incident report, e.g. 'Lorry broken down on the east side of junction A'."""
    return runtime.add_incident(req.text)


@app.get("/incidents")
def list_incidents() -> list[dict]:
    return db.active_incidents(runtime.conn, runtime.run_id)


@app.post("/incidents/{incident_id}/clear")
def clear_incident(incident_id: int) -> list[dict]:
    return runtime.clear_incident(incident_id)


@app.get("/agents")
def agents() -> dict:
    from app.agents.base import NAMES
    return {name: {"jid": f"{name}@{config.XMPP_HOST}", "role": role} for name, role in NAMES.items()}


@app.get("/agents/messages")
def agent_messages(after_id: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500)) -> list[dict]:
    """Messages of the current run, oldest first; pass the last id seen as ``after_id`` to poll."""
    import json
    rows = runtime.conn.execute(
        "SELECT * FROM agent_messages WHERE run_id = ? AND id > ? ORDER BY id LIMIT ?",
        (runtime.run_id, after_id, limit),
    ).fetchall()
    return [{**dict(r), "content": json.loads(r["content"])} for r in rows]
