"""Time-step traffic simulator for two interconnected intersections (A and B).

One call to ``step()`` advances one second:
  1. vehicles arrive (seeded random arrivals, plus vehicles reaching the end of a link),
  2. green approaches discharge vehicles (eastbound A -> link -> B, westbound B -> link -> A),
  3. each signal advances; when a cycle ends, the pending signal plan is applied and the
     ``on_cycle_end`` hook is called (the agents will use this hook in adaptive mode).
"""
from __future__ import annotations

import random
from collections import deque
from typing import Callable

from app import config
from app.simulation.scenarios import SCENARIOS

INTERSECTIONS = ("A", "B")
APPROACHES = ("N", "S", "E", "W")
PHASE_OF = {"N": "NS", "S": "NS", "E": "EW", "W": "EW"}
# Where a vehicle discharged from an approach goes: (intersection, approach) it joins, or None (leaves).
ROUTES = {("A", "W"): ("B", "W"), ("B", "E"): ("A", "E")}


class Approach:
    def __init__(self, intersection: str, name: str):
        self.intersection = intersection
        self.name = name
        self.queue: deque[int] = deque()   # tick at which each waiting vehicle joined the queue
        self.credit = 0.0                  # fractional discharge capacity built up while green
        self.incident = False
        self.departed = 0
        self.total_wait = 0                # sum of waits of departed vehicles (seconds)
        self.cycle_arrivals = 0            # arrivals since the current cycle started

    def waiting_time(self, now: int) -> float:
        """Average wait of the vehicles currently in the queue."""
        if not self.queue:
            return 0.0
        return sum(now - t for t in self.queue) / len(self.queue)


class Link:
    """One-way road between the intersections; holds vehicles still driving."""

    def __init__(self, source: tuple[str, str], target: tuple[str, str]):
        self.source = source
        self.target = target
        self.in_transit: deque[int] = deque()   # tick at which each vehicle reaches the target


class Signal:
    """Two-phase signal: NS green -> all-red -> EW green -> all-red."""

    def __init__(self, ns_green: int, ew_green: int):
        self.plan = {"NS": ns_green, "EW": ew_green}
        self.pending_plan: dict[str, int] | None = None
        self.stage = 0
        self.elapsed = 0
        self.cycles_completed = 0

    def stages(self) -> list[tuple[str, int]]:
        return [("NS", self.plan["NS"]), ("ALL_RED", config.ALL_RED_SECONDS),
                ("EW", self.plan["EW"]), ("ALL_RED", config.ALL_RED_SECONDS)]

    @property
    def current(self) -> str:
        return self.stages()[self.stage][0]

    @property
    def cycle_length(self) -> int:
        return sum(d for _, d in self.stages())

    def remaining(self) -> int:
        return self.stages()[self.stage][1] - self.elapsed

    def advance(self) -> bool:
        """Advance one second; return True when a full cycle has just ended."""
        self.elapsed += 1
        if self.elapsed < self.stages()[self.stage][1]:
            return False
        self.elapsed = 0
        self.stage = (self.stage + 1) % 4
        if self.stage != 0:
            return False
        self.cycles_completed += 1
        if self.pending_plan:
            self.plan = self.pending_plan
            self.pending_plan = None
        return True


class Simulator:
    def __init__(self, scenario: str = "normal", seed: int = config.DEFAULT_SEED, mode: str = "fixed"):
        if scenario not in SCENARIOS:
            raise ValueError(f"unknown scenario: {scenario}")
        self.scenario = scenario
        self.seed = seed
        self.mode = mode
        self.rng = random.Random(seed)
        self.tick = 0
        self.rates = dict(SCENARIOS[scenario]["rates"])
        self.approaches = {(i, a): Approach(i, a) for i in INTERSECTIONS for a in APPROACHES}
        self.signals = {i: Signal(config.FIXED_GREEN, config.FIXED_GREEN) for i in INTERSECTIONS}
        self.links = {src: Link(src, dst) for src, dst in ROUTES.items()}
        self.exited = 0
        self.max_queue = 0
        self.blocked_by_spillback = 0      # vehicle-seconds held back because a link was full
        self.on_cycle_end: Callable[[str, dict], None] | None = None
        for key in SCENARIOS[scenario]["incidents"]:
            self.set_incident(*key, active=True)

    # ----- control (used by the API and, later, by the agents) -----
    def set_plan(self, intersection: str, ns_green: int, ew_green: int) -> None:
        """Set a new signal plan. Set at the very start of a cycle (when the agents decide), it
        applies to that cycle; set in the middle of a cycle, it waits for the next one."""
        for g in (ns_green, ew_green):
            if not config.MIN_GREEN <= g <= config.MAX_GREEN:
                raise ValueError(f"green time {g} outside {config.MIN_GREEN}-{config.MAX_GREEN} s")
        cycle = ns_green + ew_green + 2 * config.ALL_RED_SECONDS
        if not config.MIN_CYCLE <= cycle <= config.MAX_CYCLE:
            raise ValueError(f"cycle {cycle} outside {config.MIN_CYCLE}-{config.MAX_CYCLE} s")
        signal = self.signals[intersection]
        plan = {"NS": int(ns_green), "EW": int(ew_green)}
        if signal.stage == 0 and signal.elapsed == 0:
            signal.plan = plan
            signal.pending_plan = None
        else:
            signal.pending_plan = plan

    def set_incident(self, intersection: str, approach: str, active: bool = True) -> None:
        self.approaches[(intersection, approach)].incident = active

    def link_occupancy(self, source: tuple[str, str]) -> int:
        """Vehicles on the link: still driving plus already queued at the downstream approach."""
        link = self.links[source]
        return len(link.in_transit) + len(self.approaches[link.target].queue)

    # ----- simulation -----
    def step(self) -> None:
        now = self.tick
        self._arrivals(now)
        self._discharge(now)
        for name, signal in self.signals.items():
            if signal.advance():
                stats = self.cycle_stats(name)
                for a in APPROACHES:
                    self.approaches[(name, a)].cycle_arrivals = 0
                if self.on_cycle_end:
                    self.on_cycle_end(name, stats)
        total_queue = sum(len(ap.queue) for ap in self.approaches.values())
        self.max_queue = max(self.max_queue, total_queue)
        self.tick += 1

    def run(self, ticks: int) -> None:
        for _ in range(ticks):
            self.step()

    def _arrivals(self, now: int) -> None:
        for key, rate in self.rates.items():
            if self.rng.random() < rate:
                ap = self.approaches[key]
                ap.queue.append(now)
                ap.cycle_arrivals += 1
        for link in self.links.values():
            while link.in_transit and link.in_transit[0] <= now:
                link.in_transit.popleft()
                ap = self.approaches[link.target]
                ap.queue.append(now)
                ap.cycle_arrivals += 1

    def _discharge(self, now: int) -> None:
        for (inter, name), ap in self.approaches.items():
            if self.signals[inter].current != PHASE_OF[name] or not ap.queue:
                ap.credit = 0.0
                continue
            rate = config.DISCHARGE_RATE * (config.INCIDENT_FACTOR if ap.incident else 1.0)
            ap.credit += rate
            while ap.credit >= 1.0 and ap.queue:
                route = ROUTES.get((inter, name))
                if route and self.link_occupancy((inter, name)) >= config.LINK_CAPACITY:
                    self.blocked_by_spillback += 1
                    ap.credit = min(ap.credit, 1.0)
                    break
                joined = ap.queue.popleft()
                ap.total_wait += now - joined
                ap.departed += 1
                ap.credit -= 1.0
                if route:
                    self.links[(inter, name)].in_transit.append(now + config.LINK_TRAVEL_TIME)
                else:
                    self.exited += 1

    # ----- reporting -----
    def cycle_stats(self, intersection: str) -> dict:
        now = self.tick
        return {
            "intersection": intersection,
            "tick": now,
            "approaches": {
                a: {
                    "queue": len(self.approaches[(intersection, a)].queue),
                    "waiting_time": round(self.approaches[(intersection, a)].waiting_time(now), 1),
                    "arrivals": self.approaches[(intersection, a)].cycle_arrivals,
                    "incident": self.approaches[(intersection, a)].incident,
                }
                for a in APPROACHES
            },
        }

    def average_wait(self) -> float:
        """Average delay per vehicle: departed vehicles' waits plus waits so far of those still queued."""
        now = self.tick
        waits = sum(ap.total_wait + sum(now - t for t in ap.queue) for ap in self.approaches.values())
        vehicles = sum(ap.departed + len(ap.queue) for ap in self.approaches.values())
        return round(waits / vehicles, 2) if vehicles else 0.0

    def summary(self) -> dict:
        return {
            "scenario": self.scenario,
            "mode": self.mode,
            "seed": self.seed,
            "ticks": self.tick,
            "average_wait": self.average_wait(),
            "vehicles_waiting": sum(len(ap.queue) for ap in self.approaches.values()),
            "max_queue": self.max_queue,
            "throughput": self.exited,
            "blocked_by_spillback": self.blocked_by_spillback,
        }

    def state(self) -> dict:
        now = self.tick
        return {
            **self.summary(),
            "intersections": {
                i: {
                    "phase": self.signals[i].current,
                    "phase_remaining": self.signals[i].remaining(),
                    "plan": dict(self.signals[i].plan),
                    "cycle_length": self.signals[i].cycle_length,
                    "approaches": {
                        a: {
                            "queue": len(self.approaches[(i, a)].queue),
                            "waiting_time": round(self.approaches[(i, a)].waiting_time(now), 1),
                            "incident": self.approaches[(i, a)].incident,
                        }
                        for a in APPROACHES
                    },
                }
                for i in INTERSECTIONS
            },
            "links": {
                f"{src[0]}->{link.target[0]}": {
                    "in_transit": len(link.in_transit),
                    "occupancy": self.link_occupancy(src),
                    "capacity": config.LINK_CAPACITY,
                }
                for src, link in self.links.items()
            },
        }
