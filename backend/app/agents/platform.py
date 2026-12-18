from __future__ import annotations

import asyncio
import atexit
import os
import subprocess
import sys
import threading
import time
from typing import Any

import spade
from spade.container import check_port_in_use

from app import BACKEND_DIR, config
from app.agents.base import NAMES
from app.agents.congestion_agent import CongestionAgent
from app.agents.monitoring_agent import MonitoringAgent
from app.agents.signal_agent import SignalAgent
from app.simulation import Simulator

PASSWORD = "traffic-local-only"


class AgentPlatform:
    def __init__(self, client_port: int = config.XMPP_CLIENT_PORT, server_port: int = config.XMPP_SERVER_PORT):
        self.client_port = client_port
        self.server_port = server_port
        self.sim: Simulator | None = None
        self.loop: asyncio.AbstractEventLoop | None = None
        self.agents: dict[str, Any] = {}
        self.messages: list[dict] = []
        self._lock = threading.Lock()
        self._ready = threading.Event()
        self._error: BaseException | None = None
        self._stop: asyncio.Event | None = None
        self._thread: threading.Thread | None = None
        self._server: subprocess.Popen | None = None
        self._server_log = None

    # ----- lifecycle -----
    def start(self, timeout: float = 60) -> "AgentPlatform":
        self._ensure_xmpp_server(timeout)
        self._thread = threading.Thread(target=self._thread_main, name="spade-platform", daemon=True)
        self._thread.start()
        if not self._ready.wait(timeout):
            self._stop_xmpp_server()
            raise RuntimeError("SPADE agent platform did not start in time")
        if self._error:
            self._stop_xmpp_server()
            raise RuntimeError(f"SPADE agent platform failed to start: {self._error!r}") from self._error
        return self

    def _ensure_xmpp_server(self, timeout: float) -> None:
        if check_port_in_use(self.client_port, config.XMPP_HOST):
            return   # a server is already running (e.g. launched by the start script)
        log_dir = BACKEND_DIR / "logs"
        log_dir.mkdir(exist_ok=True)
        self._server_log = open(log_dir / "xmpp_server.log", "ab")
        self._server = subprocess.Popen(
            [sys.executable, "-m", "spade.cli", "run", "--memory",
             "--client_port", str(self.client_port), "--server_port", str(self.server_port)],
            cwd=BACKEND_DIR, env=os.environ.copy(),
            stdout=self._server_log, stderr=subprocess.STDOUT,
        )
        deadline = time.monotonic() + timeout
        while not check_port_in_use(self.client_port, config.XMPP_HOST):
            if self._server.poll() is not None:
                raise RuntimeError("XMPP server exited; see backend/logs/xmpp_server.log")
            if time.monotonic() > deadline:
                self._stop_xmpp_server()
                raise RuntimeError("XMPP server did not start in time")
            time.sleep(0.2)

    def _stop_xmpp_server(self) -> None:
        if self._server and self._server.poll() is None:
            if sys.platform == "win32":   # also stops PyJabber's worker processes
                subprocess.run(["taskkill", "/PID", str(self._server.pid), "/T", "/F"],
                               capture_output=True, check=False)
            else:
                self._server.terminate()
            self._server.wait(timeout=10)
        self._server = None
        if self._server_log:
            self._server_log.close()
            self._server_log = None

    def _thread_main(self) -> None:
        try:
            spade.run(self._main())
        except BaseException as error:   # noqa: BLE001 - reported to the caller of start()
            self._error = error
        finally:
            self._ready.set()

    async def _main(self) -> None:
        self.loop = asyncio.get_running_loop()
        self._stop = asyncio.Event()
        self.agents = {
            "monitor": MonitoringAgent("monitor", PASSWORD, self),
            "congestion": CongestionAgent("congestion", PASSWORD, self),
            "signal": SignalAgent("signal", PASSWORD, self),
        }
        for agent in self.agents.values():
            await agent.start(auto_register=True)
        self._ready.set()
        await self._stop.wait()
        for agent in self.agents.values():
            await agent.stop()

    def stop(self) -> None:
        if self.loop and self._stop and not self.loop.is_closed():
            self.loop.call_soon_threadsafe(self._stop.set)
        if self._thread:
            self._thread.join(timeout=15)
        self._stop_xmpp_server()

    # ----- used by the agents -----
    def record(self, sender: str, receiver: str, performative: str, message_type: str,
               conversation_id: str, body: dict) -> None:
        with self._lock:
            self.messages.append({
                "id": len(self.messages) + 1,
                "tick": self.sim.tick if self.sim else None,
                "sender": sender, "receiver": receiver,
                "performative": performative, "message_type": message_type,
                "conversation_id": conversation_id, "content": body,
            })

    # ----- used by the API and scripts -----
    def run_adaptive(self, sim: Simulator, ticks: int) -> None:
        """Advance ``sim`` by ``ticks`` seconds with the agents deciding every cycle."""
        future = asyncio.run_coroutine_threadsafe(self._run(sim, ticks), self.loop)
        future.result(timeout=max(60, ticks))

    async def _run(self, sim: Simulator, ticks: int) -> None:
        self.sim = sim
        ended: list[dict] = []
        sim.on_cycle_end = lambda name, stats: ended.append(stats)
        try:
            for _ in range(ticks):
                sim.step()
                while ended:
                    await self.agents["monitor"].decide(ended.pop(0))
        finally:
            sim.on_cycle_end = None

    def report_incident(self, sim: Simulator, text: str) -> dict:
        """Agent 1 analyses a text incident report and marks it on ``sim``."""
        self.sim = sim
        future = asyncio.run_coroutine_threadsafe(self.agents["monitor"].handle_incident(text), self.loop)
        return future.result(timeout=30)

    def new_run(self) -> None:
        """Forget the beliefs of the previous run (demand history, negotiations)."""
        async def reset():
            self.agents["congestion"].reset_beliefs()
            self.agents["signal"].reset_beliefs()
        asyncio.run_coroutine_threadsafe(reset(), self.loop).result(timeout=10)

    def messages_after(self, after_id: int = 0, limit: int = 200) -> list[dict]:
        with self._lock:
            return self.messages[after_id:after_id + limit]

    def take_messages(self, after_id: int) -> list[dict]:
        with self._lock:
            return list(self.messages[after_id:])

    @staticmethod
    def describe() -> dict:
        return {name: {"jid": f"{name}@{config.XMPP_HOST}", "role": role} for name, role in NAMES.items()}


_platform: AgentPlatform | None = None
_platform_lock = threading.Lock()


def get_platform() -> AgentPlatform:
    """The process-wide platform, started on first use (SPADE's container is a singleton)."""
    global _platform
    with _platform_lock:
        if _platform is None:
            _platform = AgentPlatform().start()
            atexit.register(_platform.stop)
        return _platform
