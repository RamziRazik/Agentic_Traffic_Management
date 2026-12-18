"""Integration tests: the three SPADE agents over XMPP (slower: starts the agent platform once)."""
import pytest
from fastapi.testclient import TestClient

from app.agents import logic
from app.agents.platform import get_platform
from app.main import app
from app.simulation import Simulator


@pytest.fixture(scope="module")
def platform():
    return get_platform()


def run_with_agents(platform, scenario, ticks, seed=42):
    platform.new_run()
    sim = Simulator(scenario, seed, "adaptive")
    start = len(platform.messages)
    platform.run_adaptive(sim, ticks)
    return sim, platform.messages[start:]


def run_reference(scenario, ticks, seed=42):
    """The same rules without SPADE, for comparison."""
    sim, history, ended = Simulator(scenario, seed, "adaptive"), {}, []
    sim.on_cycle_end = lambda name, stats: ended.append(stats)
    for _ in range(ticks):
        sim.step()
        while ended:
            report = logic.assess(logic.observe(sim, ended.pop(0)), history)
            plan, _ = logic.negotiate(report)
            sim.set_plan(report["intersection"], plan["NS"], plan["EW"])
    return sim


def test_one_decision_follows_the_protocol(platform):
    _, messages = run_with_agents(platform, "normal", 64)
    first = [m for m in messages if m["conversation_id"] == messages[0]["conversation_id"]]
    flow = [(m["sender"], m["receiver"], m["performative"], m["message_type"]) for m in first]
    assert flow[:3] == [
        ("monitor", "congestion", "inform", "TRAFFIC_STATE"),
        ("congestion", "signal", "inform", "CONGESTION_REPORT"),
        ("signal", "congestion", "propose", "TIMING_PROPOSAL"),
    ]
    assert flow[-3] == ("signal", "monitor", "request", "SIGNAL_PLAN")
    assert {f[1] for f in flow[-2:]} == {"signal", "congestion"}
    assert all(f[3] == "PLAN_APPLIED" for f in flow[-2:])


def test_agents_reject_and_revise_in_peak_hour(platform):
    _, messages = run_with_agents(platform, "peak", 900)
    rejects = [m for m in messages if m["performative"] == "reject-proposal"]
    assert rejects, "expected at least one rejected proposal in peak hour"
    conv = rejects[0]["conversation_id"]
    types = [m["message_type"] for m in messages if m["conversation_id"] == conv]
    assert types.count("TIMING_PROPOSAL") == 2


def test_spade_agents_match_the_reference_rules(platform):
    sim, _ = run_with_agents(platform, "peak", 900)
    assert sim.summary() == run_reference("peak", 900).summary()


@pytest.mark.parametrize("scenario", ["peak", "uneven", "incident"])
def test_adaptive_beats_fixed_with_same_traffic(platform, scenario):
    fixed = Simulator(scenario, 42, "fixed")
    fixed.run(1800)
    adaptive, _ = run_with_agents(platform, scenario, 1800)
    assert adaptive.summary()["average_wait"] < fixed.summary()["average_wait"]


def test_agent1_reads_incident_and_agents_react(platform):
    platform.new_run()
    sim = Simulator("normal", 42, "adaptive")
    result = platform.report_incident(sim, "Serious accident on the west side of junction A, one lane blocked")
    assert result["source"] == "fallback" and result["incident"].severity == "High"
    assert sim.approaches[("A", "W")].incident
    start = len(platform.messages)
    platform.run_adaptive(sim, 130)
    states = [m for m in platform.messages[start:] if m["message_type"] == "TRAFFIC_STATE"
              and m["content"]["intersection"] == "A"]
    assert states and states[0]["content"]["approaches"]["W"]["incident"] is True


def test_api_adaptive_mode_logs_messages(platform, tmp_path):
    app.state.db_path = tmp_path / "api.db"
    with TestClient(app) as client:
        state = client.post("/simulation/reset", json={"scenario": "peak", "mode": "adaptive"}).json()
        assert state["mode"] == "adaptive"
        client.post("/simulation/step", json={"ticks": 200})
        messages = client.get("/agents/messages").json()
        assert messages and messages[0]["performative"] == "inform"
        later = client.get("/agents/messages", params={"after_id": messages[-1]["id"]}).json()
        assert later == []


def test_api_compare_fixed_and_adaptive(platform, tmp_path):
    from fastapi.testclient import TestClient
    from app import main
    main.app.state.db_path = tmp_path / "compare.db"
    with TestClient(main.app) as client:
        client.post("/simulation/reset", json={"scenario": "normal", "mode": "adaptive"})
        before = client.get("/simulation/state").json()
        r = client.post("/evaluation/compare", json={"scenario": "peak", "ticks": 600, "sample_every": 120}).json()
        assert [p["t"] for p in r["series"]] == [0, 120, 240, 360, 480, 600]
        assert r["adaptive"]["average_wait"] < r["fixed"]["average_wait"] and r["change_percent"] < 0
        assert client.get("/simulation/state").json() == before          # live run untouched
        after = client.post("/simulation/step", json={"ticks": 120}).json()
        assert after["ticks"] == 120 and after["scenario"] == "normal"
