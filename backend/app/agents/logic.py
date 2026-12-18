"""Decision rules used by the agents. Pure functions, so every decision can be tested and explained.

- Agent 1 (Monitoring):  observe()        -> TRAFFIC_STATE content
- Agent 2 (Congestion):  assess()         -> CONGESTION_REPORT content
                         review()         -> accept-proposal / reject-proposal
- Agent 3 (Signal):      propose(), revise() -> TIMING_PROPOSAL content
"""
from __future__ import annotations

from collections import deque

from app import config
from app.simulation.simulator import APPROACHES, PHASE_OF, Simulator

CLEARANCE = 2 * config.ALL_RED_SECONDS
OTHER_PHASE = {"NS": "EW", "EW": "NS"}


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def service_rate(incident: bool) -> float:
    return config.DISCHARGE_RATE * (config.INCIDENT_FACTOR if incident else 1.0)


# ---------------------------------------------------------------- Agent 1: perceive
def observe(sim: Simulator, cycle_stats: dict) -> dict:
    """Sensor reading for one intersection at the end of its cycle, plus what the link sensors see."""
    inter = cycle_stats["intersection"]
    signal = sim.signals[inter]
    state = {
        "intersection": inter,
        "tick": cycle_stats["tick"],
        "cycle_length": signal.cycle_length,
        "plan": dict(signal.plan),
        "approaches": cycle_stats["approaches"],
        "incoming": {},          # vehicles already driving towards this intersection on the link
        "outgoing_link": None,   # the link this intersection feeds, with the downstream signal plan
    }
    for (src_inter, src_app), link in sim.links.items():
        target_inter, target_app = link.target
        if target_inter == inter:
            state["incoming"][target_app] = len(link.in_transit)
        if src_inter == inter:
            downstream = sim.signals[target_inter]
            state["outgoing_link"] = {
                "feeding_approach": src_app,
                "downstream": f"{target_inter}.{target_app}",
                "occupancy": sim.link_occupancy((src_inter, src_app)),
                "capacity": config.LINK_CAPACITY,
                "downstream_green_share": round(
                    downstream.plan[PHASE_OF[target_app]] / downstream.cycle_length, 3),
            }
    return state


# ---------------------------------------------------------------- Agent 2: reason + predict
def congestion_score(queue: int, waiting_time: float, incident: bool) -> float:
    return round(queue * 2 + waiting_time / 5 + (10 if incident else 0), 1)


def congestion_level(score: float) -> str:
    for limit, name in config.CONGESTION_LEVELS:
        if score < limit:
            return name
    return "Severe"


def assess(state: dict, history: dict[tuple[str, str], deque]) -> dict:
    """Scores every approach, predicts next-cycle demand and checks the outgoing link.

    ``history`` is Agent 2's memory: per approach, (arrivals, cycle length) of the last cycles.
    """
    inter = state["intersection"]
    cycle = state["cycle_length"]
    approaches = {}
    for a in APPROACHES:
        obs = state["approaches"][a]
        past = history.setdefault((inter, a), deque(maxlen=config.HISTORY_CYCLES))
        past.append((obs["arrivals"], cycle))
        predicted_rate = sum(n for n, _ in past) / sum(c for _, c in past)
        incoming = state["incoming"].get(a, 0)
        need = obs["queue"] + incoming + predicted_rate * cycle
        score = congestion_score(obs["queue"], obs["waiting_time"], obs["incident"])
        approaches[a] = {
            "queue": obs["queue"],
            "score": score,
            "level": congestion_level(score),
            "predicted_rate": round(predicted_rate, 3),
            "incoming": incoming,
            "need": round(need, 1),
            "required_green": round(need / service_rate(obs["incident"]), 1),
            "incident": obs["incident"],
        }
    phases = {p: max(approaches[a]["required_green"] for a in APPROACHES if PHASE_OF[a] == p)
              for p in ("NS", "EW")}
    link = state["outgoing_link"]
    report = {
        "intersection": inter,
        "tick": state["tick"],
        "current_plan": state["plan"],
        "approaches": approaches,
        "phase_demand": phases,
        "severe": [a for a in APPROACHES if approaches[a]["level"] == "Severe"],
        "outgoing_link": None,
    }
    if link:
        feed = link["feeding_approach"]
        report["outgoing_link"] = {
            **link,
            "feeding_phase": PHASE_OF[feed],
            "feeding_need": approaches[feed]["need"],
            "feeding_rate": service_rate(approaches[feed]["incident"]),
            "risk": link["occupancy"] >= config.SPILLBACK_RISK * link["capacity"],
        }
    return report


def projected_link_occupancy(link: dict, green: float) -> float:
    """Vehicles on the link after the feeding phase gives ``green`` seconds."""
    sent = min(link["feeding_need"], green * link["feeding_rate"])
    drained = green * config.DISCHARGE_RATE * link["downstream_green_share"]
    return link["occupancy"] + sent - drained


def link_green_limit(link: dict) -> int:
    """Longest green the feeding phase can get without overflowing the link (at least MIN_GREEN)."""
    green = config.MAX_GREEN
    while green > config.MIN_GREEN and projected_link_occupancy(link, green) > link["capacity"]:
        green -= 1
    return green


def review(report: dict, proposal: dict) -> dict:
    """Agent 2 checks Agent 3's proposal. Returns {"accept": bool, "reason": str, "constraint": dict|None}.

    Rule 1: a Severe approach must get at least SEVERE_MIN_GREEN.
    Rule 2: the phase feeding the link must not overflow it (spill-back).
    When both apply to the same phase, Rule 2 wins: sending vehicles into a full link
    would block the upstream junction as well.
    """
    link = report["outgoing_link"]
    limit = link_green_limit(link) if link else None
    notes = []
    for a in report["severe"]:
        phase = PHASE_OF[a]
        floor = config.SEVERE_MIN_GREEN
        if link and phase == link["feeding_phase"] and limit < floor:
            floor = limit
            notes.append(f"Severe approach {a} limited to {limit} s by the full link to {link['downstream']}")
        if proposal[phase] < floor:
            return {"accept": False, "constraint": {"phase": phase, "min": floor},
                    "reason": f"approach {a} is Severe but phase {phase} gets only {proposal[phase]} s"}
    if link and proposal[link["feeding_phase"]] > limit:
        phase = link["feeding_phase"]
        return {"accept": False, "constraint": {"phase": phase, "max": limit},
                "reason": (f"{phase} green {proposal[phase]} s would overflow the link to {link['downstream']} "
                           f"({link['occupancy']}/{link['capacity']} vehicles now)")}
    notes.insert(0, "no Severe approach starved and no link overflow")
    return {"accept": True, "constraint": None, "reason": "; ".join(notes)}


# ---------------------------------------------------------------- Agent 3: decide
def _fit(ns: float, ew: float, keep: str | None = None) -> tuple[int, int]:
    """Rounds and clamps green times into the min/max green and cycle limits.
    ``keep`` names a phase whose time must not change (only the other phase is adjusted)."""
    g = {"NS": int(round(clamp(ns, config.MIN_GREEN, config.MAX_GREEN))),
         "EW": int(round(clamp(ew, config.MIN_GREEN, config.MAX_GREEN)))}
    while g["NS"] + g["EW"] + CLEARANCE > config.MAX_CYCLE:
        p = OTHER_PHASE[keep] if keep else max(g, key=g.get)
        g[p] -= 1
    while g["NS"] + g["EW"] + CLEARANCE < config.MIN_CYCLE:
        p = OTHER_PHASE[keep] if keep else min(g, key=g.get)
        g[p] += 1
    return g["NS"], g["EW"]


def propose(report: dict) -> dict:
    """Splits the green time in proportion to the predicted demand of each phase."""
    req_ns = max(report["phase_demand"]["NS"], 1.0)
    req_ew = max(report["phase_demand"]["EW"], 1.0)
    total = req_ns + req_ew
    green = clamp(total, config.MIN_CYCLE - CLEARANCE, config.MAX_CYCLE - CLEARANCE)
    ns, ew = _fit(green * req_ns / total, green * (1 - req_ns / total))
    notes = [f"demand NS {req_ns:.0f} s / EW {req_ew:.0f} s of green needed"]
    platoon = {a: v["incoming"] for a, v in report["approaches"].items() if v["incoming"]}
    if platoon:
        notes.append("includes vehicles arriving from the other intersection: "
                     + ", ".join(f"{a} +{n}" for a, n in platoon.items()))
    return {"intersection": report["intersection"], "NS": ns, "EW": ew,
            "cycle": ns + ew + CLEARANCE, "reason": "; ".join(notes)}


def negotiate(report: dict) -> tuple[dict, list[dict]]:
    """The whole Agent 3 / Agent 2 negotiation in one function (same rules and rounds as the
    SPADE agents). Used by tests to check the agents, and to explain a decision step by step."""
    trail = []
    proposal = propose(report)
    for round_no in range(1, config.MAX_NEGOTIATION_ROUNDS + 1):
        verdict = review(report, proposal)
        trail.append({"round": round_no, "proposal": proposal, **verdict})
        if verdict["accept"]:
            return proposal, trail
        if round_no < config.MAX_NEGOTIATION_ROUNDS:
            proposal = revise(proposal, verdict["constraint"])
    current = report["current_plan"]
    return {"intersection": report["intersection"], "NS": current["NS"], "EW": current["EW"],
            "reason": "no agreement after 2 rounds: current plan kept (safe default)"}, trail


def revise(proposal: dict, constraint: dict) -> dict:
    """Agent 3 changes its proposal to meet Agent 2's constraint. The other phase keeps its time
    (so the cycle gets shorter or longer) unless the cycle limits force a change."""
    phase = constraint["phase"]
    plan = {"NS": proposal["NS"], "EW": proposal["EW"]}
    if "max" in constraint:
        plan[phase] = constraint["max"]
        reason = f"{phase} reduced to {constraint['max']} s to avoid link spill-back"
    else:
        plan[phase] = constraint["min"]
        reason = f"{phase} raised to {constraint['min']} s for a Severe approach"
    ns, ew = _fit(plan["NS"], plan["EW"], keep=phase)
    return {"intersection": proposal["intersection"], "NS": ns, "EW": ew,
            "cycle": ns + ew + CLEARANCE, "reason": reason}


