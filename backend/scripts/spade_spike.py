"""SPADE spike: two agents negotiate once over the embedded XMPP server.

Signal agent sends a FIPA "propose"; Congestion agent replies "accept-proposal".
Run:  .venv\\Scripts\\python.exe scripts\\spade_spike.py   (from the backend folder)
"""
import asyncio
import json
import os
from pathlib import Path

# Keep the XMPP server's certificates inside the project, not in %LOCALAPPDATA% on C:.
os.environ.setdefault("PYJABBER_HOME", str(Path(__file__).resolve().parents[1] / ".pyjabber"))

import spade
from spade.agent import Agent
from spade.behaviour import CyclicBehaviour, OneShotBehaviour
from spade.message import Message
from spade.template import Template

RESULT = {}


class CongestionAgent(Agent):
    class ReviewProposal(CyclicBehaviour):
        async def run(self):
            msg = await self.receive(timeout=10)
            if not msg:
                return
            proposal = json.loads(msg.body)
            print(f"[congestion] got {msg.get_metadata('performative')} from {msg.sender}: {proposal}")
            reply = msg.make_reply()
            reply.set_metadata("performative", "accept-proposal")
            reply.body = json.dumps({"accepted": proposal, "reason": "no Severe approach starved"})
            await self.send(reply)

    async def setup(self):
        template = Template()
        template.set_metadata("performative", "propose")
        self.add_behaviour(self.ReviewProposal(), template)


class SignalAgent(Agent):
    class Propose(OneShotBehaviour):
        async def run(self):
            msg = Message(to="congestion@localhost")
            msg.set_metadata("performative", "propose")
            msg.set_metadata("conversation_id", "cycle-1")
            msg.body = json.dumps({"A": {"NS": 14, "EW": 42}})
            await self.send(msg)
            print("[signal] sent propose")
            reply = await self.receive(timeout=10)
            if reply:
                RESULT["performative"] = reply.get_metadata("performative")
                RESULT["conversation_id"] = reply.get_metadata("conversation_id")
                RESULT["body"] = json.loads(reply.body)
                print(f"[signal] got {RESULT['performative']}: {RESULT['body']}")

    async def setup(self):
        self.add_behaviour(self.Propose())


async def main():
    congestion = CongestionAgent("congestion@localhost", "secret")
    signal = SignalAgent("signal@localhost", "secret")
    await congestion.start()
    await signal.start()
    for _ in range(30):
        if RESULT:
            break
        await asyncio.sleep(0.5)
    await signal.stop()
    await congestion.stop()


if __name__ == "__main__":
    spade.run(main(), embedded_xmpp_server=True)
    ok = RESULT.get("performative") == "accept-proposal" and RESULT.get("conversation_id") == "cycle-1"
    print("SPIKE RESULT:", "PASS" if ok else f"FAIL {RESULT}")
