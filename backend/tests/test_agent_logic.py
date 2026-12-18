from collections import deque

import pytest

from app import config
from app.agents import logic


def make_report(ns_need=10.0, ew_need=10.0, severe=(), link=None, current=(30, 30)):
    """A small CONGESTION_REPORT for intersection A."""
    approaches = {a: {"incoming": 0} for a in "NSEW"}
    return {
        "intersection": "A",
        "tick": 0,
        "current_plan": {"NS": current[0], "EW": current[1]},
        "approaches": approaches,
        "phase_demand": {"NS": ns_need, "EW": ew_need},
        "severe": list(severe),
        "outgoing_link": link,
    }


def make_link(occupancy, need=40.0, downstream_share=0.4):
    return {"feeding_approach": "W", "feeding_phase": "EW", "downstream": "B.W",
            "occupancy": occupancy, "capacity": config.LINK_CAPACITY, "feeding_need": need,
            "feeding_rate": config.DISCHARGE_RATE, "downstream_green_share": downstream_share,
            "risk": occupancy >= config.SPILLBACK_RISK * config.LINK_CAPACITY}


@pytest.mark.parametrize("queue, wait, incident, level", [
    (0, 0, False, "Low"),
    (6, 0, False, "Moderate"),
    (12, 10, False, "High"),
    (18, 40, False, "Severe"),          # 18*2 + 40/5 = 44
    (4, 0, True, "Moderate"),           # 4*2 + incident 10 = 18
    (5, 0, True, "High"),               # 5*2 + incident 10 = 20
])
def test_congestion_level_rules(queue, wait, incident, level):
    assert logic.congestion_level(logic.congestion_score(queue, wait, incident)) == level


def test_prediction_is_moving_average_of_last_three_cycles():
    state = {"intersection": "A", "tick": 0, "cycle_length": 60, "plan": {"NS": 28, "EW": 28},
             "incoming": {}, "outgoing_link": None,
             "approaches": {a: {"queue": 0, "waiting_time": 0, "arrivals": 0, "incident": False} for a in "NSEW"}}
    history = {}
    for arrivals in (6, 12, 18, 24):
        state["approaches"]["N"]["arrivals"] = arrivals
        report = logic.assess(state, history)
    # last three cycles: 12 + 18 + 24 = 54 vehicles in 180 s
    assert report["approaches"]["N"]["predicted_rate"] == pytest.approx(54 / 180, abs=1e-3)
    assert isinstance(history[("A", "N")], deque) and len(history[("A", "N")]) == 3


def test_busier_phase_gets_more_green():
    proposal = logic.propose(make_report(ns_need=15, ew_need=60))
    assert proposal["EW"] > proposal["NS"]


@pytest.mark.parametrize("ns_need, ew_need", [(1, 1), (5, 200), (200, 5), (300, 300), (40, 45)])
def test_proposals_stay_within_limits(ns_need, ew_need):
    p = logic.propose(make_report(ns_need, ew_need))
    assert config.MIN_GREEN <= p["NS"] <= config.MAX_GREEN
    assert config.MIN_GREEN <= p["EW"] <= config.MAX_GREEN
    assert config.MIN_CYCLE <= p["NS"] + p["EW"] + 2 * config.ALL_RED_SECONDS <= config.MAX_CYCLE


def test_starving_a_severe_approach_is_rejected_then_fixed():
    report = make_report(ns_need=5, ew_need=200, severe=["N"])
    first = logic.propose(report)
    assert first["NS"] < config.SEVERE_MIN_GREEN
    verdict = logic.review(report, first)
    assert not verdict["accept"] and verdict["constraint"] == {"phase": "NS", "min": config.SEVERE_MIN_GREEN}
    revised = logic.revise(first, verdict["constraint"])
    assert revised["NS"] == config.SEVERE_MIN_GREEN
    assert logic.review(report, revised)["accept"]


def test_link_overflow_is_rejected_and_feeding_green_reduced():
    report = make_report(ns_need=10, ew_need=90, link=make_link(occupancy=16))
    first = logic.propose(report)
    verdict = logic.review(report, first)
    assert not verdict["accept"] and verdict["constraint"]["phase"] == "EW"
    revised = logic.revise(first, verdict["constraint"])
    assert revised["EW"] == verdict["constraint"]["max"] < first["EW"]
    assert logic.projected_link_occupancy(report["outgoing_link"], revised["EW"]) <= config.LINK_CAPACITY
    assert logic.review(report, revised)["accept"]


def test_spillback_has_priority_over_severe_minimum():
    report = make_report(ns_need=10, ew_need=90, severe=["W"], link=make_link(occupancy=20))
    plan, trail = logic.negotiate(report)
    assert plan["EW"] == config.MIN_GREEN
    assert "limited" in trail[-1]["reason"]


def test_negotiation_takes_at_most_two_rounds():
    report = make_report(ns_need=10, ew_need=90, link=make_link(occupancy=16))
    plan, trail = logic.negotiate(report)
    assert 1 <= len(trail) <= config.MAX_NEGOTIATION_ROUNDS
    assert trail[-1]["accept"]


def test_empty_link_accepts_long_green():
    report = make_report(ns_need=10, ew_need=90, link=make_link(occupancy=0, need=20))
    assert logic.review(report, logic.propose(report))["accept"]
