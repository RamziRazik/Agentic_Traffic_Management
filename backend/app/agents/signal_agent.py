"""Agent 3 - Signal Coordination Agent.
"""
from __future__ import annotations

from spade.behaviour import CyclicBehaviour

from app import config
from app.agents import logic
from app.agents.base import TrafficAgent, content, template


class SignalAgent(TrafficAgent):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.negotiations: dict[str, dict] = {}   # conversation id -> {report, proposal, round}
        self.current_plans: dict[str, dict] = {}  # beliefs: plan in force at each intersection

    def reset_beliefs(self) -> None:
        self.negotiations.clear()
        self.current_plans.clear()

    async def request_plan(self, behaviour, conv: str, plan: dict) -> None:
        await self.send_fipa(behaviour, "monitor", "request", "SIGNAL_PLAN", conv, plan)

    class Propose(CyclicBehaviour):
        """CONGESTION_REPORT (inform) -> first TIMING_PROPOSAL (propose)."""

        async def run(self):
            msg = await self.receive(timeout=1)
            if not msg:
                return
            conv = msg.get_metadata("conversation_id")
            report = content(msg)
            proposal = logic.propose(report)
            self.agent.negotiations[conv] = {"report": report, "proposal": proposal, "round": 1}
            await self.agent.send_fipa(self, "congestion", "propose", "TIMING_PROPOSAL", conv, proposal)

    class Accepted(CyclicBehaviour):
        """accept-proposal -> SIGNAL_PLAN (request) to Agent 1."""

        async def run(self):
            msg = await self.receive(timeout=1)
            if not msg:
                return
            conv = msg.get_metadata("conversation_id")
            negotiation = self.agent.negotiations.pop(conv, None)
            if negotiation:
                await self.agent.request_plan(self, conv, negotiation["proposal"])

    class Rejected(CyclicBehaviour):
        """reject-proposal -> revised proposal, or a safe default after the last round."""

        async def run(self):
            msg = await self.receive(timeout=1)
            if not msg:
                return
            conv = msg.get_metadata("conversation_id")
            negotiation = self.agent.negotiations.get(conv)
            if not negotiation:
                return
            verdict = content(msg)
            if negotiation["round"] < config.MAX_NEGOTIATION_ROUNDS:
                revised = logic.revise(negotiation["proposal"], verdict["constraint"])
                negotiation.update(proposal=revised, round=negotiation["round"] + 1)
                await self.agent.send_fipa(self, "congestion", "propose", "TIMING_PROPOSAL", conv, revised)
                return
            self.agent.negotiations.pop(conv)
            current = negotiation["report"]["current_plan"]
            safe = {"intersection": negotiation["report"]["intersection"], "NS": current["NS"],
                    "EW": current["EW"], "reason": "no agreement after 2 rounds: current plan kept (safe default)"}
            await self.agent.request_plan(self, conv, safe)

    class PlanApplied(CyclicBehaviour):
        """PLAN_APPLIED (inform): update beliefs about the plan in force."""

        async def run(self):
            msg = await self.receive(timeout=1)
            if msg:
                plan = content(msg)
                if plan.get("applied"):
                    self.agent.current_plans[plan["intersection"]] = {"NS": plan["NS"], "EW": plan["EW"]}

    async def setup(self):
        self.add_behaviour(self.Propose(), template("inform", "CONGESTION_REPORT"))
        self.add_behaviour(self.Accepted(), template("accept-proposal", "ACCEPT"))
        self.add_behaviour(self.Rejected(), template("reject-proposal", "REJECT"))
        self.add_behaviour(self.PlanApplied(), template("inform", "PLAN_APPLIED"))
