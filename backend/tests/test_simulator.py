import pytest

from app import config
from app.simulation import Simulator


def quiet_sim(**kwargs) -> Simulator:
    """A simulator with no random arrivals, so tests control every vehicle."""
    sim = Simulator(**kwargs)
    sim.rates = {key: 0.0 for key in sim.rates}
    return sim


def add_vehicles(sim: Simulator, intersection: str, approach: str, count: int) -> None:
    sim.approaches[(intersection, approach)].queue.extend([sim.tick] * count)


def set_phase(sim: Simulator, intersection: str, phase: str) -> None:
    sim.signals[intersection].stage = {"NS": 0, "EW": 2}[phase]
    sim.signals[intersection].elapsed = 0


def test_same_seed_gives_same_result():
    a, b = Simulator("peak", seed=7), Simulator("peak", seed=7)
    a.run(900)
    b.run(900)
    assert a.summary() == b.summary()


def test_different_seed_gives_different_traffic():
    a, b = Simulator("peak", seed=1), Simulator("peak", seed=2)
    a.run(900)
    b.run(900)
    assert a.summary() != b.summary()


def test_fixed_time_signal_sequence():
    sim = quiet_sim()
    signal = sim.signals["A"]
    assert signal.current == "NS" and signal.cycle_length == 64
    sim.run(30)
    assert signal.current == "ALL_RED"
    sim.run(2)
    assert signal.current == "EW"
    sim.run(32)
    assert signal.current == "NS" and signal.cycles_completed == 1


def test_green_approach_discharges_one_vehicle_every_two_seconds():
    sim = quiet_sim()
    add_vehicles(sim, "A", "N", 10)
    sim.run(10)
    assert sim.approaches[("A", "N")].departed == 5
    sim.run(10)
    assert sim.approaches[("A", "N")].departed == 10


def test_red_approach_does_not_discharge():
    sim = quiet_sim()
    add_vehicles(sim, "A", "E", 5)     # EW is red while NS is green
    sim.run(20)
    assert sim.approaches[("A", "E")].departed == 0
    assert len(sim.approaches[("A", "E")].queue) == 5


def test_incident_halves_discharge():
    sim = quiet_sim()
    sim.set_incident("A", "N")
    add_vehicles(sim, "A", "N", 10)
    sim.run(20)
    assert sim.approaches[("A", "N")].departed == 5


def test_vehicle_leaving_a_reaches_b_after_travel_time():
    sim = quiet_sim()
    set_phase(sim, "A", "EW")
    add_vehicles(sim, "A", "W", 1)
    sim.run(2)                                   # departs at tick 1
    assert sim.approaches[("A", "W")].departed == 1
    sim.run(config.LINK_TRAVEL_TIME - 1)         # up to tick 10: still driving
    assert len(sim.approaches[("B", "W")].queue) == 0
    sim.run(1)                                   # tick 11 = 1 + travel time
    assert len(sim.approaches[("B", "W")].queue) == 1


def test_vehicle_leaving_b_westbound_reaches_a():
    sim = quiet_sim()
    set_phase(sim, "B", "EW")
    add_vehicles(sim, "B", "E", 1)
    sim.run(2 + config.LINK_TRAVEL_TIME)
    assert len(sim.approaches[("A", "E")].queue) == 1


def test_full_link_blocks_upstream_discharge():
    sim = quiet_sim()
    add_vehicles(sim, "B", "W", config.LINK_CAPACITY)   # B is NS green, so B.W stays queued
    set_phase(sim, "A", "EW")
    add_vehicles(sim, "A", "W", 5)
    sim.run(10)
    assert sim.approaches[("A", "W")].departed == 0
    assert sim.blocked_by_spillback > 0


def test_side_roads_leave_the_network():
    sim = quiet_sim()
    add_vehicles(sim, "A", "N", 2)
    sim.run(4)
    assert sim.exited == 2


def test_plan_set_mid_cycle_starts_at_next_cycle():
    sim = quiet_sim()
    sim.run(5)
    sim.set_plan("A", 40, 20)
    assert sim.signals["A"].plan == {"NS": 30, "EW": 30}
    sim.run(59)
    assert sim.signals["A"].plan == {"NS": 40, "EW": 20}


def test_plan_set_at_cycle_start_applies_now():
    sim = quiet_sim()
    sim.run(64)                       # a cycle has just ended
    sim.set_plan("A", 40, 20)
    assert sim.signals["A"].plan == {"NS": 40, "EW": 20}
    assert sim.signals["A"].cycle_length == 64


@pytest.mark.parametrize("ns, ew", [(5, 30), (30, 60), (50, 50)])
def test_plan_outside_limits_is_rejected(ns, ew):
    sim = quiet_sim()
    with pytest.raises(ValueError):
        sim.set_plan("A", ns, ew)


def test_cycle_end_hook_reports_each_intersection():
    sim = quiet_sim()
    reports = []
    sim.on_cycle_end = lambda name, stats: reports.append((name, stats))
    add_vehicles(sim, "A", "E", 3)
    sim.run(64)
    assert [name for name, _ in reports] == ["A", "B"]
    assert reports[0][1]["approaches"]["E"]["queue"] == 0


def test_fixed_time_builds_queues_in_peak_hour():
    normal, peak = Simulator("normal"), Simulator("peak")
    normal.run(1800)
    peak.run(1800)
    assert peak.summary()["average_wait"] > normal.summary()["average_wait"]


def test_unknown_scenario_is_rejected():
    with pytest.raises(ValueError):
        Simulator("rush")
