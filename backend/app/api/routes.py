"""REST endpoints used by the dashboard. Each one hands the work to the runtime."""
from __future__ import annotations

import json

from fastapi import APIRouter, Query

from app import config, db
from app.api.schemas import CompareRequest, IncidentRequest, ResetRequest, StepRequest
from app.services.runtime import runtime
from app.simulation import SCENARIOS

router = APIRouter()


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "agents_running": runtime.platform is not None}


@router.get("/scenarios")
def scenarios() -> dict:
    return {name: s["label"] for name, s in SCENARIOS.items()}


@router.get("/simulation/state")
def simulation_state() -> dict:
    return runtime.state()


@router.post("/simulation/reset")
def simulation_reset(req: ResetRequest) -> dict:
    return runtime.reset(req)


@router.post("/simulation/step")
def simulation_step(req: StepRequest) -> dict:
    return runtime.step(req.ticks)


@router.post("/evaluation/compare")
def evaluation_compare(req: CompareRequest) -> dict:
    """Fixed-time vs adaptive on the same traffic; average wait sampled every ``sample_every`` s."""
    return runtime.compare(req)


@router.post("/incidents")
def report_incident(req: IncidentRequest) -> dict:
    """A plain-English incident report, e.g. 'Lorry broken down on the east side of junction A'."""
    return runtime.add_incident(req.text)


@router.get("/incidents")
def list_incidents() -> list[dict]:
    return db.active_incidents(runtime.conn, runtime.run_id)


@router.post("/incidents/{incident_id}/clear")
def clear_incident(incident_id: int) -> list[dict]:
    return runtime.clear_incident(incident_id)


@router.get("/agents")
def agents() -> dict:
    from app.agents.base import NAMES
    return {name: {"jid": f"{name}@{config.XMPP_HOST}", "role": role} for name, role in NAMES.items()}


@router.get("/agents/messages")
def agent_messages(after_id: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500)) -> list[dict]:
    """Messages of the current run, oldest first; pass the last id seen as ``after_id`` to poll."""
    rows = runtime.conn.execute(
        "SELECT * FROM agent_messages WHERE run_id = ? AND id > ? ORDER BY id LIMIT ?",
        (runtime.run_id, after_id, limit),
    ).fetchall()
    return [{**dict(r), "content": json.loads(r["content"])} for r in rows]
