"""Shared parts of the three SPADE agents: addresses, FIPA-ACL message helpers and templates."""
from __future__ import annotations

import json
from typing import TYPE_CHECKING

from spade.agent import Agent
from spade.behaviour import CyclicBehaviour
from spade.message import Message
from spade.template import Template

from app import config

if TYPE_CHECKING:
    from app.agents.platform import AgentPlatform

ONTOLOGY = "traffic-signal-control"
NAMES = {"monitor": "Traffic Monitoring Agent",
         "congestion": "Congestion Analysis Agent",
         "signal": "Signal Coordination Agent"}


def jid(name: str) -> str:
    return f"{name}@{config.XMPP_HOST}"


def template(performative: str, message_type: str) -> Template:
    """Matches one kind of message: the FIPA performative plus our message type."""
    t = Template()
    t.set_metadata("performative", performative)
    t.set_metadata("message_type", message_type)
    return t


def content(msg: Message) -> dict:
    return json.loads(msg.body)


class TrafficAgent(Agent):
    """A SPADE agent that knows the platform (for the message log) and sends FIPA-ACL messages."""

    def __init__(self, name: str, password: str, platform: "AgentPlatform"):
        super().__init__(jid(name), password)
        self.short_name = name
        self.platform = platform

    async def send_fipa(self, behaviour: CyclicBehaviour, to: str, performative: str,
                        message_type: str, conversation_id: str, body: dict) -> None:
        msg = Message(to=jid(to))
        msg.set_metadata("performative", performative)
        msg.set_metadata("message_type", message_type)
        msg.set_metadata("conversation_id", conversation_id)
        msg.set_metadata("ontology", ONTOLOGY)
        msg.body = json.dumps(body)
        await behaviour.send(msg)
        self.platform.record(self.short_name, to, performative, message_type, conversation_id, body)
