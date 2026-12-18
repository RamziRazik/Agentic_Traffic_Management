import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.agents import incident_analysis as ia
from app.main import app


# ------------------------------------------------------------------ fallback parser
@pytest.mark.parametrize("text, expected", [
    ("Lorry broken down on the east side of junction A, one lane blocked",
     ("A", "E", 1, "Medium")),
    ("Serious accident at junction B north side, two lanes blocked",
     ("B", "N", 2, "High")),
    ("Road works on the southern approach of Junction-B", ("B", "S", 1, "Low")),
    ("Eastbound traffic stopped by a crash near B junction", ("B", "W", 1, "Medium")),
    ("Road is closed west of intersection A after a fire", ("A", "W", 2, "High")),
])
def test_fallback_parser(text, expected):
    inc = ia.fallback_parse(text)
    assert (inc.intersection, inc.approach, inc.lanes_blocked, inc.severity) == expected


def test_fallback_ignores_article_a_and_busy():
    with pytest.raises(ia.IncidentParseError, match="junction"):
        ia.fallback_parse("Busy traffic near a junction on the west side")


def test_fallback_needs_a_side():
    with pytest.raises(ia.IncidentParseError, match="side"):
        ia.fallback_parse("Accident at junction A")


# ------------------------------------------------------------------ Gemini (mocked)
class FakeModels:
    def __init__(self, reply=None, error=None):
        self.reply, self.error, self.prompts = reply, error, []

    def generate_content(self, model, contents, config):
        self.prompts.append(contents)
        if self.error:
            raise self.error
        return SimpleNamespace(text=self.reply)


@pytest.fixture
def fake_gemini(monkeypatch):
    """Replaces google.genai.Client; returns the fake models object to configure."""
    from google import genai
    models = FakeModels()
    monkeypatch.setattr(genai, "Client", lambda **kwargs: SimpleNamespace(models=models))
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    return models


def answer(**fields):
    base = {"intersection": "A", "approach": "W", "lanes_blocked": 1, "severity": "Medium",
            "summary": "Bus breakdown on the west approach"}
    return json.dumps({**base, **fields})


def test_no_key_uses_fallback():
    result = ia.analyse("Lorry broken down on the east side of junction A")
    assert result["source"] == "fallback" and "no GEMINI_API_KEY" in result["note"]


def test_valid_gemini_answer_is_used(fake_gemini):
    fake_gemini.reply = answer()
    result = ia.analyse("A bus has stopped coming into the first junction from the west")
    assert result["source"] == "gemini"
    assert (result["incident"].intersection, result["incident"].approach) == ("A", "W")
    assert "coming into the first junction" in fake_gemini.prompts[0]


@pytest.mark.parametrize("reply", [
    "not json at all",
    answer(intersection="C"),                 # not a junction we have
    answer(lanes_blocked=9),                  # out of range
    answer(approach="unknown"),               # Gemini could not tell
])
def test_unusable_gemini_answer_falls_back(fake_gemini, reply):
    fake_gemini.reply = reply
    result = ia.analyse("Lorry broken down on the east side of junction A")
    assert result["source"] == "fallback" and "not usable" in result["note"]
    assert result["incident"].approach == "E"


def test_gemini_network_error_falls_back(fake_gemini):
    fake_gemini.error = ConnectionError("no internet")
    result = ia.analyse("Lorry broken down on the east side of junction A")
    assert result["source"] == "fallback" and "ConnectionError" in result["note"]


# ------------------------------------------------------------------ API (fixed mode)
@pytest.fixture
def client(tmp_path):
    app.state.db_path = tmp_path / "incidents.db"
    with TestClient(app) as c:
        yield c


def test_report_and_clear_incident(client):
    client.post("/simulation/reset", json={"scenario": "normal"})
    created = client.post("/incidents", json={"text": "Accident on the north side of junction B"}).json()
    assert created["intersection"] == "B" and created["approach"] == "N" and created["source"] == "fallback"
    state = client.get("/simulation/state").json()
    assert state["intersections"]["B"]["approaches"]["N"]["incident"] is True
    assert [i["id"] for i in client.get("/incidents").json()] == [created["id"]]

    assert client.post(f"/incidents/{created['id']}/clear").json() == []
    state = client.get("/simulation/state").json()
    assert state["intersections"]["B"]["approaches"]["N"]["incident"] is False


def test_unreadable_report_returns_422(client):
    r = client.post("/incidents", json={"text": "Something happened somewhere"})
    assert r.status_code == 422 and "junction" in r.json()["detail"]


def test_too_short_report_is_rejected(client):
    assert client.post("/incidents", json={"text": "hi"}).status_code == 422


def test_scenario_incident_is_listed(client):
    client.post("/simulation/reset", json={"scenario": "incident"})
    incidents = client.get("/incidents").json()
    assert [(i["intersection"], i["approach"], i["source"]) for i in incidents] == [("A", "W", "scenario")]


def test_clear_unknown_incident_returns_404(client):
    assert client.post("/incidents/9999/clear").status_code == 404
