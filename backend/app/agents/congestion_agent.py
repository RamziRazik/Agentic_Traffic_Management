"""Agent 2 - Congestion Analysis Agent.
"""
from __future__ import annotations

from collections import deque

from spade.behaviour import CyclicBehaviour

from app.agents import logic
from app.agents.base import TrafficAgent, content, template


class CongestionAgent(TrafficAgent):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.history: dict[tuple[str, str], deque] = {}   # beliefs: arrivals of the last cycles
        self.reports: dict[str, dict] = {}                # conversation id -> latest report

    def reset_beliefs(self) -> None:
        self.history.clear()
        self.reports.clear()

    class Analyse(CyclicBehaviour):
        """TRAFFIC_STATE (inform) -> CONGESTION_REPORT (inform) to Agent 3."""

        async def run(self):
            msg = await self.receive(timeout=1)
            if not msg:
                return
            conv = msg.get_metadata("conversation_id")
            report = logic.assess(content(msg), self.agent.history)
            self.agent.reports[conv] = report
            await self.agent.send_fipa(self, "signal", "inform", "CONGESTION_REPORT", conv, report)

    class ReviewProposal(CyclicBehaviour):
        """TIMING_PROPOSAL (propose) -> accept-proposal or reject-proposal with a reason."""

        async def run(self):
            msg = await self.receive(timeout=1)
            if not msg:
                return
            conv = msg.get_metadata("conversation_id")
            proposal = content(msg)
            verdict = logic.review(self.agent.reports[conv], proposal)
            performative = "accept-proposal" if verdict["accept"] else "reject-proposal"
            message_type = "ACCEPT" if verdict["accept"] else "REJECT"
            await self.agent.send_fipa(self, "signal", performative, message_type, conv,
                                       {"proposal": proposal, **verdict})

    class PlanApplied(CyclicBehaviour):
        """PLAN_APPLIED (inform): the conversation is over."""

        async def run(self):
            msg = await self.receive(timeout=1)
            if msg:
                self.agent.reports.pop(msg.get_metadata("conversation_id"), None)

    async def setup(self):
        self.add_behaviour(self.Analyse(), template("inform", "TRAFFIC_STATE"))
        self.add_behaviour(self.ReviewProposal(), template("propose", "TIMING_PROPOSAL"))
        self.add_behaviour(self.PlanApplied(), template("inform", "PLAN_APPLIED"))
