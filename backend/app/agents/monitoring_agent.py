"""Agent 1 - Traffic Monitoring Agent.
"""
from __future__ import annotations

import asyncio

from spade.behaviour import CyclicBehaviour

from app import config
from app.agents import incident_analysis, logic
from app.agents.base import TrafficAgent, content, template


class MonitoringAgent(TrafficAgent):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.percepts: asyncio.Queue[dict] = asyncio.Queue()   # cycle-end events from the simulator
        self.pending: dict[str, asyncio.Future] = {}            # conversation id -> decision result

    async def handle_incident(self, text: str) -> dict:
        """Reads a text incident report (Gemini, or the keyword fallback) and marks it on the road."""
        result = await asyncio.to_thread(incident_analysis.analyse, text)
        incident = result["incident"]
        self.platform.sim.set_incident(incident.intersection, incident.approach, active=True)
        return result

    async def decide(self, cycle_stats: dict) -> dict:
        """Called by the simulation runner at a cycle end; returns once the new plan is applied."""
        conversation_id = f"{cycle_stats['intersection']}-t{cycle_stats['tick']}"
        future = asyncio.get_running_loop().create_future()
        self.pending[conversation_id] = future
        await self.percepts.put({"conversation_id": conversation_id, "stats": cycle_stats})
        try:
            return await asyncio.wait_for(future, config.DECISION_TIMEOUT)
        except asyncio.TimeoutError:
            return {"applied": False, "reason": "agents did not answer in time; current plan kept"}
        finally:
            self.pending.pop(conversation_id, None)

    class Perceive(CyclicBehaviour):
        """Reads the sensors when a cycle ends and sends TRAFFIC_STATE (inform) to Agent 2."""

        async def run(self):
            try:
                percept = await asyncio.wait_for(self.agent.percepts.get(), timeout=1)
            except asyncio.TimeoutError:
                return
            state = logic.observe(self.agent.platform.sim, percept["stats"])
            await self.agent.send_fipa(self, "congestion", "inform", "TRAFFIC_STATE",
                                       percept["conversation_id"], state)

    class ApplyPlan(CyclicBehaviour):
        """Receives SIGNAL_PLAN (request) from Agent 3, applies it, and confirms with PLAN_APPLIED."""

        async def run(self):
            msg = await self.receive(timeout=1)
            if not msg:
                return
            plan = content(msg)
            conv = msg.get_metadata("conversation_id")
            sim = self.agent.platform.sim
            try:
                sim.set_plan(plan["intersection"], plan["NS"], plan["EW"])
                result = {**plan, "applied": True}
            except ValueError as error:
                result = {**plan, "applied": False, "reason": str(error)}
            for receiver in ("signal", "congestion"):
                await self.agent.send_fipa(self, receiver, "inform", "PLAN_APPLIED", conv, result)
            future = self.agent.pending.get(conv)
            if future and not future.done():
                future.set_result(result)

    async def setup(self):
        self.add_behaviour(self.Perceive())
        self.add_behaviour(self.ApplyPlan(), template("request", "SIGNAL_PLAN"))
